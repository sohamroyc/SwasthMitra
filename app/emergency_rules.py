# Hard-coded safety overrides for immediate classification

EMERGENCY_TRIGGERS = [
    "unconscious",
    "unconsciousness",
    "passed out",
    "severe bleeding",
    "bleeding heavily",
    "can't stop bleeding",
    "difficulty breathing",
    "can't breathe",
    "choking",
    "chest pain",
    "heart attack",
    "seizure",
    "fit",
    "severe burn",
    "major burn",
    "head injury",
    "head trauma",
    "suicide",
    "suicidal",
    "kill myself",
    "want to die"
]

def check_emergency(text: str) -> bool:
    """
    Checks if any emergency trigger is present in the text.
    Returns True if an emergency is detected.
    """
    text_lower = text.lower()
    for trigger in EMERGENCY_TRIGGERS:
        if trigger in text_lower:
            return True
    return False

EMERGENCY_RESPONSE = "This may be serious. Please call your local emergency number immediately."
