from typing import TypedDict, List, Literal, Sequence, Annotated
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage
from langgraph.graph import StateGraph, START, END
from langchain_google_genai import ChatGoogleGenerativeAI
from app.prompts import SYSTEM_PROMPT
from app.emergency_rules import check_emergency, EMERGENCY_RESPONSE
from app.report import format_report
from app.hospital import suggest_hospitals
import os
import operator
import requests
from dotenv import load_dotenv

load_dotenv()

def download_twilio_media(url: str):
    sid = os.getenv("TWILIO_ACCOUNT_SID")
    token = os.getenv("TWILIO_AUTH_TOKEN")
    if not sid or not token: return None
    try:
        response = requests.get(url, auth=(sid, token), timeout=10)
        if response.status_code == 200:
             return response.content
    except Exception as e:
        print(f"Error downloading media: {e}")
    return None

# Initialize Gemini 2.5 Flash
llm = ChatGoogleGenerativeAI(
    model="gemini-2.5-flash-lite",
    temperature=0.3
)

class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], operator.add]
    current_severity: Literal["LOW", "MODERATE", "CRITICAL", "UNKNOWN"]
    detected_symptoms: List[str]
    user_language: str
    report_requested: bool
    final_response: str
    requires_hospital: bool
    location: dict
    media_urls: list

# Define nodes for the LangGraph workflow

def detect_emergency_level(state: AgentState) -> dict:
    # Rule-based emergency check on the latest user message
    last_msg = state["messages"][-1].content
    is_emergency = check_emergency(last_msg)
    
    if is_emergency:
        return {
            "current_severity": "CRITICAL",
            "final_response": EMERGENCY_RESPONSE,
            "requires_hospital": True
        }
    
    return {"current_severity": state.get("current_severity", "UNKNOWN")}


def collect_symptoms(state: AgentState) -> dict:
    # Gather symptoms using LLM
    last_msg = state["messages"][-1].content

    # Safely handle missing API key for testing
    if not os.getenv("GEMINI_API_KEY") or os.getenv("GEMINI_API_KEY") == "your_gemini_api_key":
        return {"detected_symptoms": ["burn"]}

    system_msg = SystemMessage(content="You are an expert at extracting medical symptoms from user text. Return only a comma-separated list of symptoms based on the message. If none, return empty.")
    human_msg = HumanMessage(content=last_msg)
    
    response = llm.invoke([system_msg, human_msg])
    symptoms_text = response.content

    symptoms_list = [s.strip() for s in symptoms_text.split(",")] if symptoms_text else []
    
    current_symptoms = state.get("detected_symptoms", [])
    current_symptoms.extend(symptoms_list)
    
    return {"detected_symptoms": list(set(current_symptoms))}


def ask_followup_questions(state: AgentState) -> dict:
    # Safely handle missing API key
    if not os.getenv("GEMINI_API_KEY") or os.getenv("GEMINI_API_KEY") == "your_gemini_api_key":
        mock_response = "Does it look blistered?"
        if len(state["messages"]) > 2:
            mock_response = "READY_FOR_FIRST_AID"
        
        if "READY_FOR_FIRST_AID" in mock_response:
             return {"final_response": ""}
        return {"messages": [AIMessage(content=mock_response)], "final_response": mock_response}

    # Check if we should ask follow-ups. If we already have enough symptoms or history is long, we might skip.
    messages = [SystemMessage(content=SYSTEM_PROMPT)] + list(state["messages"])
    # Guide the LLM to either ask follow-ups or provide steps
    guide_msg = SystemMessage(content="If you need more information to assess the situation, ask 1-3 clarifying questions. Otherwise, output 'READY_FOR_FIRST_AID'.")
    messages.append(guide_msg)
    
    response = llm.invoke(messages)
    
    if "READY_FOR_FIRST_AID" in response.content:
        return {"final_response": ""} # Ready to generate steps
    
    # Only return the new AI message if it asked questions
    new_message = AIMessage(content=response.content)
    return {"messages": [new_message], "final_response": response.content}

def decision_node(state: AgentState) -> dict:
    severity = state.get("current_severity", "UNKNOWN")
    if severity == "CRITICAL":
        return state # Already set by emergency node
        
    symptoms_str = ", ".join(state.get("detected_symptoms", []))
    
    # Safely handle missing API key
    if not os.getenv("GEMINI_API_KEY") or os.getenv("GEMINI_API_KEY") == "your_gemini_api_key":
         if "burn" in symptoms_str: return {"current_severity": "LOW"}
         return {"current_severity": "LOW"}
    
    # Simple heuristic classification using LLM
    sys_msg = SystemMessage(content="Classify the following symptoms into severity: LOW, MODERATE, or CRITICAL. Reply with ONLY the word.")
    human_msg = HumanMessage(content=symptoms_str)
    
    response = llm.invoke([sys_msg, human_msg])
    raw_response = response.content.strip().upper()
    
    if "CRITICAL" in raw_response: severity = "CRITICAL"
    elif "MODERATE" in raw_response: severity = "MODERATE"
    else: severity = "LOW"
    
    return {"current_severity": severity}

def generate_first_aid_steps(state: AgentState) -> dict:
    # Safely handle missing API key
    if not os.getenv("GEMINI_API_KEY") or os.getenv("GEMINI_API_KEY") == "your_gemini_api_key":
        mock_steps = "- Cool the burn under running room-temperature water for 10 minutes.\n- Do not pop any blisters.\n- If symptoms worsen, seek immediate medical help."
        return {"final_response": mock_steps, "messages": [AIMessage(content=mock_steps)]}

    # AI generates first aid steps based on the full conversation history
    messages = [SystemMessage(content=SYSTEM_PROMPT)] + list(state["messages"])
    guide_msg = SystemMessage(content="Provide actionable, bulleted first aid steps. Keep it under 6 lines. End with: 'If symptoms worsen, seek immediate medical help.'")
    messages.append(guide_msg)
    
    response = llm.invoke(messages)
    new_message = AIMessage(content=response.content)
    return {"final_response": response.content, "messages": [new_message]}

def suggest_nearby_hospital(state: AgentState) -> dict:
    # Append hospital info if Moderate/Critical
    location = state.get("location")
    if location:
        hospitals = suggest_hospitals(latitude=location["lat"], longitude=location["lon"])
    else:
        hospitals = suggest_hospitals()
        
    hospital_text = "\n\n🏥 Nearby Emergency Centers:\n"
    for h in hospitals:
        hospital_text += f"- {h['name']} ({h['distance']})\n"
        
    current_response = state.get("final_response", "")
    return {"final_response": current_response + hospital_text}

def generate_report(state: AgentState) -> dict:
    # Finalize the report
    if state.get("report_requested", False):
        report = format_report(
            symptoms=state.get("detected_symptoms", []),
            severity=state.get("current_severity", "UNKNOWN"),
            first_aid_provided=state.get("final_response", ""),
            recommended_action="Seek medical evaluation if symptoms persist."
        )
        return {"final_response": state.get("final_response", "") + "\n\n" + report}
    return {}

# ---- Graph Routing Logic ----

def route_based_on_emergency(state: AgentState) -> str:
    if state.get("current_severity") == "CRITICAL" and state.get("requires_hospital"):
        return "suggest_nearby_hospital"
    return "collect_symptoms"

def route_based_on_followups(state: AgentState) -> str:
    # If LLM generated follow-ups, return them to the user (END)
    # If LLM said it's ready, proceed to decision
    if state.get("final_response") != "":
        return "end" # End graph, reply to user
    return "decision_node"

def route_based_on_severity(state: AgentState) -> Literal["suggest_nearby_hospital", "generate_first_aid_steps"]:
    if state.get("current_severity") in ["CRITICAL", "MODERATE"]:
        return "suggest_nearby_hospital"
    return "generate_first_aid_steps"

# Build the LangGraph with StateGraph
builder = StateGraph(AgentState)

builder.add_node("detect_emergency_level", detect_emergency_level)
builder.add_node("collect_symptoms", collect_symptoms)
builder.add_node("ask_followup_questions", ask_followup_questions)
builder.add_node("decision_node", decision_node)
builder.add_node("generate_first_aid_steps", generate_first_aid_steps)
builder.add_node("suggest_nearby_hospital", suggest_nearby_hospital)
builder.add_node("generate_report", generate_report)

# Define edges
builder.add_edge(START, "detect_emergency_level")
builder.add_conditional_edges("detect_emergency_level", route_based_on_emergency, {
    "suggest_nearby_hospital": "suggest_nearby_hospital",
    "collect_symptoms": "collect_symptoms"
})

builder.add_edge("collect_symptoms", "ask_followup_questions")
builder.add_conditional_edges("ask_followup_questions", route_based_on_followups, {
    "end": "generate_report",
    "decision_node": "decision_node"
})

builder.add_edge("decision_node", "generate_first_aid_steps")
builder.add_conditional_edges("generate_first_aid_steps", route_based_on_severity, {
    "suggest_nearby_hospital": "suggest_nearby_hospital",
    "generate_first_aid_steps": "generate_report"
})

builder.add_edge("suggest_nearby_hospital", "generate_report")
builder.add_edge("generate_report", END)

# Compile graph
medibot_graph = builder.compile()

# ---- Local CLI Runner ----

def run_medibot(user_msg: str, conversation_history: List[BaseMessage] = None, location: dict = None, media_urls: list = None):
    if conversation_history is None:
        conversation_history = []
        
    extracted_text = user_msg.strip()
    
    if media_urls:
         import google.generativeai as genai
         genai.configure(api_key=os.environ.get("GEMINI_API_KEY"))
         model = genai.GenerativeModel("gemini-2.5-flash-lite")
         
         prompt = "Transcribe the audio or describe the user's medical condition shown in the image. Be a direct translation/representation of the user's intent. If there's text, incorporate it."
         contents = [prompt]
         if extracted_text:
             contents.append(extracted_text)
             
         for media in media_urls:
             data = download_twilio_media(media["url"])
             if data:
                 contents.append({
                     "mime_type": media["content_type"],
                     "data": data
                 })
                 
         try:
             res = model.generate_content(contents)
             extracted_text = res.text
         except Exception as e:
             print(f"Error analyzing media: {e}")
             if not extracted_text:
                 extracted_text = "[User shared attachment but it could not be processed due to API error]"
                 
    if not extracted_text:
        extracted_text = "[User shared location]" if location else "[Empty Message]"
        
    conversation_history.append(HumanMessage(content=extracted_text))
    
    # Initialize state
    initial_state = {
        "messages": conversation_history,
        "current_severity": "UNKNOWN",
        "detected_symptoms": [],
        "user_language": "en",
        "report_requested": False,
        "final_response": "",
        "requires_hospital": False,
        "location": location,
        "media_urls": media_urls
    }
    
    final_state = medibot_graph.invoke(initial_state)
    
    # Update history with AI response if we ended via followup
    if final_state["final_response"]:
        conversation_history.append(AIMessage(content=final_state["final_response"]))
        
    return final_state["final_response"], conversation_history

if __name__ == "__main__":
    print("--- MediBot Local Tester ---")
    print("Type 'exit' to quit\n")
    
    history = []
    while True:
        try:
            msg = input("User: ")
            if msg.lower() in ["exit", "quit", "q"]:
                break
                
            output, history = run_medibot(msg, history)
            print(f"\nMediBot:\n{output}\n{'-'*30}")
            
        except Exception as e:
            print(f"Error: {e}")
