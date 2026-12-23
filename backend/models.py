from sqlalchemy import ForeignKey, Date
from sqlalchemy import Column, Integer, String, DateTime
from sqlalchemy.sql import func
from backend.database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)

    full_name = Column(String(100), nullable=False)

    email = Column(
        String(255),
        unique=True,
        index=True,
        nullable=False
    )

    password_hash = Column(String(255), nullable=False)

    created_at = Column(
        DateTime,
        server_default=func.now(),
        nullable=False
    )

    from sqlalchemy import ForeignKey, Date

class FamilyMember(Base):
    __tablename__ = "family_members"

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False,
        index=True
    )

    full_name = Column(String(100), nullable=False)

    relationship = Column(String(50), nullable=False)

    date_of_birth = Column(Date, nullable=True)

    blood_group = Column(String(10), nullable=True)

    medical_conditions = Column(String(500), nullable=True)

    created_at = Column(
        DateTime,
        server_default=func.now(),
        nullable=False
    )