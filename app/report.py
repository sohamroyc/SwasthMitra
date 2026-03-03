from datetime import datetime

def format_report(symptoms: list[str], severity: str, first_aid_provided: str, recommended_action: str) -> str:
    """
    Formats the interaction into the standardized report structure.
    """
    current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    symptoms_str = ", ".join(symptoms) if symptoms else "None reported"
    
    report = f"""--- MEDIBOT REPORT ---
SYMPTOMS: {symptoms_str}
SEVERITY: {severity}
FIRST AID PROVIDED: {first_aid_provided}
RECOMMENDED ACTION: {recommended_action}
DATE & TIME: {current_time}
----------------------"""
    return report
