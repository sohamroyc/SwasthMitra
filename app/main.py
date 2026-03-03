from fastapi import FastAPI, Request
from twilio.twiml.messaging_response import MessagingResponse
import os
from dotenv import load_dotenv
from app.agent import run_medibot
from fastapi.responses import Response

# Load environment variables
load_dotenv()

app = FastAPI(title="MediBot API")

# Simple in-memory storage for testing
# (In production, use Redis/PostgreSQL)
conversations = {}

@app.post("/webhook")
async def twilio_webhook(request: Request):
    # Get the incoming message
    form_data = await request.form()
    incoming_msg = form_data.get('Body', '').strip()
    sender = form_data.get('From', '')
    
    # Extract Location
    lat = form_data.get('Latitude')
    lon = form_data.get('Longitude')
    location = {"lat": float(lat), "lon": float(lon)} if lat and lon else None

    # Extract Media
    num_media = int(form_data.get('NumMedia', 0))
    media_urls = []
    for i in range(num_media):
        media_urls.append({
            "url": form_data.get(f'MediaUrl{i}'),
            "content_type": form_data.get(f'MediaContentType{i}')
        })

    print(f"Received message from {sender}: {incoming_msg}")
    if location: print(f"Location received: {location}")
    if media_urls: print(f"Media received: {len(media_urls)} files")

    # Retrieve history
    history = conversations.get(sender, [])
    
    try:
        # Pass incoming_msg to LangGraph agent
        response_text, updated_history = run_medibot(
            user_msg=incoming_msg, 
            conversation_history=history,
            location=location,
            media_urls=media_urls
        )
        
        # Save updated history (keep last 10 messages max for memory)
        conversations[sender] = updated_history[-10:]
    except Exception as e:
        import traceback
        print(f"Error processing message: {e}")
        traceback.print_exc()
        response_text = "I'm having trouble connecting to my knowledge base right now. If this is an emergency, please dial your local emergency line immediately."

    # Create Twilio response
    response = MessagingResponse()
    response.message(response_text)
    
    return Response(content=str(response), media_type="application/xml")

@app.get("/health")
def health_check():
    return {"status": "healthy"}
