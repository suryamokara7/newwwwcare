import os
import jwt

from pathlib import Path
from datetime import datetime, timedelta, timezone, date
from dotenv import load_dotenv

from fastapi import FastAPI, Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.responses import FileResponse
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from pwdlib import PasswordHash

from backend.database import Base, engine, get_db
from backend.models import User, FamilyMember


# Load environment settings
load_dotenv(Path(__file__).resolve().parent / ".env")

SECRET_KEY = os.getenv("JWT_SECRET_KEY")
ALGORITHM = "HS256"
EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "60"))

if not SECRET_KEY or len(SECRET_KEY) < 32:
    raise RuntimeError("JWT secret key is missing or invalid")


# Database setup
Base.metadata.create_all(bind=engine)


# Initialize CareWatch
app = FastAPI(
    title="CareWatch API",
    description="AI-powered CareWatch application",
    version="1.0.0"
)


# Security setup
password_hasher = PasswordHash.recommended()
DUMMY_HASH = password_hasher.hash("dummy-account-password")
security = HTTPBearer()


# Registration model
class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=1, max_length=100)
    email: EmailStr = Field(max_length=255)
    password: str = Field(min_length=8, max_length=128)


# Login model
class LoginRequest(BaseModel):
    email: EmailStr = Field(max_length=255)
    password: str = Field(min_length=8, max_length=128)


# Create JWT token
def create_access_token(user_id: int):
    now = datetime.now(timezone.utc)

    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(minutes=EXPIRE_MINUTES)
    }

    return jwt.encode(
        payload,
        SECRET_KEY,
        algorithm=ALGORITHM
    )


# Verify logged-in user
def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):
    try:
        payload = jwt.decode(
            credentials.credentials,
            SECRET_KEY,
            algorithms=[ALGORITHM],
            options={"require": ["sub", "exp", "iat"]}
        )

        user_id = int(payload["sub"])

    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"}
        )

    user = db.query(User).filter(
        User.id == user_id
    ).first()

    if not user:
        raise HTTPException(
            status_code=401,
            detail="User not found"
        )

    return user


# Homepage
@app.get("/")
def home():
    frontend_file = Path(__file__).resolve().parent.parent / "frontend" / "carewatch.html"
    return FileResponse(frontend_file)


# Health check
@app.get("/health")
def health():
    return {"status": "healthy"}


# Register new account
@app.post("/register", status_code=201)
def register(
    data: RegisterRequest,
    db: Session = Depends(get_db)
):
    email = data.email.lower()
    full_name = data.full_name.strip()

    if not full_name:
        raise HTTPException(
            status_code=422,
            detail="Name cannot be empty"
        )

    existing_user = db.query(User).filter(
        User.email == email
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="Email already registered"
        )

    new_user = User(
        full_name=full_name,
        email=email,
        password_hash=password_hasher.hash(data.password)
    )

    db.add(new_user)

    try:
        db.commit()

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Email already registered"
        )

    db.refresh(new_user)

    return {
        "message": "Account created successfully!",
        "user_id": new_user.id,
        "full_name": new_user.full_name,
        "email": new_user.email
    }


# Login with JWT authentication
@app.post("/login")
def login(
    data: LoginRequest,
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(
        User.email == data.email.lower()
    ).first()

    valid, updated_hash = password_hasher.verify_and_update(
        data.password,
        user.password_hash if user else DUMMY_HASH
    )

    if not user or not valid:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    if updated_hash:
        user.password_hash = updated_hash
        db.commit()

    access_token = create_access_token(user.id)

    return {
        "message": "Login successful!",
        "access_token": access_token,
        "token_type": "bearer",
        "user_id": user.id,
        "full_name": user.full_name,
        "email": user.email
    }


# Protected user profile
@app.get("/profile")
def profile(
    user: User = Depends(get_current_user)
):
    return {
        "user_id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "created_at": user.created_at
    }

class FamilyMemberRequest(BaseModel):
    full_name: str = Field(min_length=1, max_length=100)
    relationship: str = Field(min_length=1, max_length=50)
    date_of_birth: date | None = None
    blood_group: str | None = Field(default=None, max_length=10)
    medical_conditions: str | None = Field(default=None, max_length=500)

@app.post("/family-members", status_code=201)
def add_family_member(
    request: FamilyMemberRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    member = FamilyMember(
        user_id=user.id,
        full_name=request.full_name,
        relationship=request.relationship,
        date_of_birth=request.date_of_birth,
        blood_group=request.blood_group,
        medical_conditions=request.medical_conditions
    )

    db.add(member)
    db.commit()
    db.refresh(member)

    return {
        "message": "Family member added successfully!",
        "member_id": member.id,
        "full_name": member.full_name,
        "relationship": member.relationship,
        "date_of_birth": member.date_of_birth,
        "blood_group": member.blood_group,
        "medical_conditions": member.medical_conditions
    }

@app.get("/family-members")
def get_family_members(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    members = db.query(FamilyMember).filter(
        FamilyMember.user_id == user.id
    ).all()

    return {
        "total_members": len(members),
        "family_members": [
            {
                "member_id": member.id,
                "full_name": member.full_name,
                "relationship": member.relationship,
                "date_of_birth": member.date_of_birth,
                "blood_group": member.blood_group,
                "medical_conditions": member.medical_conditions
            }
            for member in members
        ]
    }

@app.put("/family-members/{member_id}")
def update_family_member(
    member_id: int,
    request: FamilyMemberRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    member = db.query(FamilyMember).filter(
        FamilyMember.id == member_id,
        FamilyMember.user_id == user.id
    ).first()

    if not member:
        raise HTTPException(
            status_code=404,
            detail="Family member not found"
        )

    member.full_name = request.full_name
    member.relationship = request.relationship
    member.date_of_birth = request.date_of_birth
    member.blood_group = request.blood_group
    member.medical_conditions = request.medical_conditions

    db.commit()
    db.refresh(member)

    return {
        "message": "Family member updated successfully!",
        "member_id": member.id,
        "full_name": member.full_name,
        "relationship": member.relationship,
        "date_of_birth": member.date_of_birth,
        "blood_group": member.blood_group,
        "medical_conditions": member.medical_conditions
    }

@app.put("/family-members/{member_id}")
def update_family_member(
    member_id: int,
    request: FamilyMemberRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    member = db.query(FamilyMember).filter(
        FamilyMember.id == member_id,
        FamilyMember.user_id == user.id
    ).first()

    if not member:
        raise HTTPException(
            status_code=404,
            detail="Family member not found"
        )

    member.full_name = request.full_name
    member.relationship = request.relationship
    member.date_of_birth = request.date_of_birth
    member.blood_group = request.blood_group
    member.medical_conditions = request.medical_conditions

    db.commit()
    db.refresh(member)

    return {
        "message": "Family member updated successfully!",
        "member_id": member.id,
        "full_name": member.full_name,
        "relationship": member.relationship,
        "date_of_birth": member.date_of_birth,
        "blood_group": member.blood_group,
        "medical_conditions": member.medical_conditions
    }

@app.delete("/family-members/{member_id}")
def delete_family_member(
    member_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    member = db.query(FamilyMember).filter(
        FamilyMember.id == member_id,
        FamilyMember.user_id == user.id
    ).first()

    if not member:
        raise HTTPException(
            status_code=404,
            detail="Family member not found"
        )

    db.delete(member)
    db.commit()

    return {
        "message": "Family member deleted successfully!",
        "member_id": member_id
    }

# CareWatch Frontend Connection

from fastapi.responses import FileResponse
from pathlib import Path

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"

@app.get("/carewatch")
def carewatch_frontend():
    return FileResponse(FRONTEND_DIR / "carewatch.html")

def health_assistant(message: str):
    text = message.lower().strip()

    disclaimer = (
        "CareWatch provides general health information, "
        "not medical diagnosis."
    )

    emergency_keywords = [
        "chest pain",
        "difficulty breathing",
        "cannot breathe",
        "can't breathe",
        "trouble breathing",
        "shortness of breath",
        "severe bleeding",
        "unconscious",
        "stroke",
        "suicidal",
        "kill myself",
        "heart attack",
        "sudden severe headache",
        "severe abdominal pain",
        "vomiting blood",
        "fainted",
        "seizure"
    ]

    if any(word in text for word in emergency_keywords):
        return {
            "risk_level": "URGENT",
            "response": (
                "Your symptoms may indicate an emergency. "
                "Seek immediate medical assistance. "
                "Call 112 if you are in India, or your local "
                "emergency number. Do not wait for this chatbot."
            ),
            "disclaimer": disclaimer
        }

    symptoms = []
    advice = []
    questions = []

    # Fever
    if any(word in text for word in [
        "fever", "high temperature", "feeling feverish"
    ]):
        symptoms.append("Fever")
        advice.append(
            "Rest, drink fluids and monitor your temperature."
        )
        questions.append("What is your measured temperature?")

    # Headache
    if any(word in text for word in [
        "headache", "head pain", "head hurts"
    ]):
        symptoms.append("Headache")
        advice.append(
            "Rest in a quiet room and stay hydrated."
        )
        questions.append(
            "Did your headache start suddenly or gradually?"
        )

    # Cough
    if any(word in text for word in [
        "cough", "coughing"
    ]):
        symptoms.append("Cough")
        advice.append(
            "Drink fluids and avoid smoke and dust."
        )
        questions.append("Is your cough dry or with mucus?")

    # Cold
    if any(word in text for word in [
        "runny nose", "sneezing", "blocked nose",
        "stuffy nose", "common cold"
    ]):
        symptoms.append("Cold symptoms")
        advice.append(
            "Rest, stay hydrated and consider saline nasal spray."
        )

    # Stomach pain
    if any(word in text for word in [
        "stomach pain", "stomach hurts", "stomach ache",
        "stomachache", "abdominal pain", "belly pain"
    ]):
        symptoms.append("Stomach discomfort")
        advice.append(
            "For mild discomfort, sip water and avoid heavy meals."
        )
        questions.append("Where exactly is the pain?")
        advice.append(
            "Seek urgent care if the pain is severe or worsening."
        )

    # Vomiting
    if any(word in text for word in [
        "vomiting", "vomit", "nausea", "throwing up"
    ]):
        symptoms.append("Nausea or vomiting")
        advice.append(
            "Try small, frequent sips of oral rehydration solution."
        )
        questions.append("Can you keep fluids down?")

    # Diarrhea
    if any(word in text for word in [
        "diarrhea", "diarrhoea", "loose motions",
        "loose stools"
    ]):
        symptoms.append("Diarrhea")
        advice.append(
            "Drink oral rehydration solution to replace lost fluids."
        )
        questions.append("Is there any blood in your stool?")

    # Dizziness
    if any(word in text for word in [
        "dizzy", "dizziness", "lightheaded"
    ]):
        symptoms.append("Dizziness")
        advice.append(
            "Sit or lie down somewhere safe and avoid driving."
        )
        questions.append("Have you fainted or nearly fainted?")

    # Body pain
    if any(word in text for word in [
        "body pain", "body ache", "muscle pain"
    ]):
        symptoms.append("Body pain")
        advice.append(
            "Rest and avoid strenuous physical activity."
        )

    # Weakness
    if any(word in text for word in [
        "weakness", "weak", "tired", "fatigue"
    ]):
        symptoms.append("Weakness or fatigue")
        advice.append(
            "Rest, stay hydrated and eat regular balanced meals."
        )
        questions.append("Is the weakness sudden or on one side?")

    # Sore throat
    if any(word in text for word in [
        "sore throat", "throat pain", "throat hurts"
    ]):
        symptoms.append("Sore throat")
        advice.append(
            "Drink warm fluids and avoid smoke."
        )
        questions.append("Are you having difficulty swallowing?")

    # Diabetes
    if any(word in text for word in [
        "diabetes", "blood sugar"
    ]):
        symptoms.append("Blood sugar concern")
        advice.append(
            "Follow your prescribed diabetes care plan "
            "and check your blood sugar if possible."
        )
        questions.append("What is your latest blood sugar reading?")

    # Prepare chatbot response
    if symptoms:
        response = (
            "I'm sorry you're feeling unwell.\n\n"
            "Symptoms mentioned:\n"
            + ", ".join(symptoms)
            + "\n\nWhat you can do for mild symptoms:\n"
            + "\n".join(
                "- " + item for item in advice
            )
            + "\n\nPlease tell me:\n"
            + "- How old are you?\n"
            + "- When did your symptoms start?\n"
            + "- How severe are they?\n"
            + "\n".join(
                "- " + item for item in questions
            )
            + "\n\nContact a healthcare professional if symptoms "
            "persist or worsen. Seek urgent care for severe symptoms, "
            "confusion, sudden weakness, inability to drink, "
            "or difficulty breathing."
        )

    else:
        response = (
            "I'm here to help. I could not identify your symptoms "
            "from this message.\n\n"
            "Please describe:\n"
            "- What symptoms are you experiencing?\n"
            "- When did they start?\n"
            "- How severe are they?\n"
            "- What is your age?\n\n"
            "Seek urgent medical care if your symptoms are severe."
        )

    return {
        "risk_level": "NOT_ASSESSED",
        "response": response,
        "disclaimer": disclaimer
    }

# CareWatch Health Assistant API

class AIConsultationRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


@app.post("/ai-consultation")
def ai_consultation(
    request: AIConsultationRequest,
    user: User = Depends(get_current_user)
):
    return health_assistant(request.message)

# CareWatch Voice Monitoring API

from backend.voice_service import analyze_voice


class VoiceMonitoringRequest(BaseModel):
    transcript: str = Field(min_length=1, max_length=5000)


@app.post("/voice-monitoring")
def voice_monitoring(
    request: VoiceMonitoringRequest,
    user: User = Depends(get_current_user)
):
    return analyze_voice(request.transcript)