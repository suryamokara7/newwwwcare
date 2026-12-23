# CareWatch Voice Monitoring Engine

from datetime import datetime, timezone


def analyze_voice(transcript: str):

    text = transcript.lower().strip()

    emergency_keywords = [
        "chest pain",
        "cannot breathe",
        "difficulty breathing",
        "shortness of breath",
        "severe bleeding",
        "help me",
        "unconscious"
    ]

    symptom_keywords = [
        "fever",
        "cough",
        "headache",
        "dizziness",
        "weakness",
        "stomach pain",
        "vomiting",
        "tired"
    ]

    emergencies = [
        word for word in emergency_keywords
        if word in text
    ]

    symptoms = [
        word for word in symptom_keywords
        if word in text
    ]

    if emergencies:
        status = "URGENT"
        response = (
            "Possible emergency detected. "
            "Seek immediate medical assistance. "
            "Call 112 in India if you are in immediate danger."
        )

    elif symptoms:
        status = "SYMPTOM_DETECTED"
        response = (
            "Health symptoms detected. "
            "Please describe your symptoms in more detail "
            "and seek medical advice as appropriate."
        )

    else:
        status = "NOT_ASSESSED"
        response = (
            "No matching warning keywords detected. "
            "This does not mean you are medically safe."
        )

    return {
        "transcript": transcript,
        "status": status,
        "detected_symptoms": symptoms,
        "emergency_keywords": emergencies,
        "response": response,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "disclaimer": "Educational assistance, not medical diagnosis."
    }