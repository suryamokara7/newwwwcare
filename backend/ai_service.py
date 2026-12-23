def health_assistant(message: str):
    text = message.lower().strip()

    emergency_keywords = [
        "chest pain",
        "difficulty breathing",
        "cannot breathe",
        "severe bleeding",
        "unconscious",
        "stroke",
        "suicidal"
    ]

    if any(word in text for word in emergency_keywords):
        return {
            "risk_level": "URGENT",
            "response": (
                "Your message may indicate a medical emergency. "
                "Seek immediate medical assistance. "
                "Call 112 in India if you are in immediate danger."
            )
        }

    if "fever" in text:
        response = (
            "How long have you had the fever? "
            "What is your measured temperature? "
            "Are you experiencing any other symptoms?"
        )

    elif "headache" in text:
        response = (
            "When did your headache start? "
            "How severe is it on a scale of 1 to 10? "
            "Did it begin suddenly?"
        )

    elif "cough" in text:
        response = (
            "How long have you had the cough? "
            "Is it dry or accompanied by mucus? "
            "Do you have fever or breathing difficulties?"
        )

    elif "diabetes" in text:
        response = (
            "Have you recently checked your blood sugar? "
            "Are you experiencing any new symptoms?"
        )

    elif "stomach" in text:
        response = (
            "Where exactly is the discomfort? "
            "When did it start? "
            "Do you have vomiting or fever?"
        )

    else:
        response = (
            "Please describe your symptoms, when they started, "
            "and how severe they are."
        )

    return {
        "risk_level": "NOT_ASSESSED",
        "response": response,
        "disclaimer": (
            "CareWatch provides educational health assistance, "
            "not medical diagnosis. Seek professional medical advice."
        )
    }