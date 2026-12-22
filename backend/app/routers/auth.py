from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import StudentVerification, User
from app.db.postgres import get_db
from app.domain.auth import (
    create_session,
    get_current_user,
    issue_otp,
    verify_otp_code,
)
from app.services.seed import DEMO_USERS

router = APIRouter(prefix="/api/auth", tags=["auth"])


class PhoneOtpRequest(BaseModel):
    phone: str


class PhoneOtpVerify(BaseModel):
    phone: str
    code: str
    full_name: str | None = None


class CollegeEmailOtpRequest(BaseModel):
    email: str


class CollegeEmailOtpVerify(BaseModel):
    email: str
    code: str


class DemoLoginRequest(BaseModel):
    role: str  # student | kitchen | delivery | admin


def _serialize_user(user: User) -> dict:
    return {
        "id": user.id,
        "phone": user.phone,
        "full_name": user.full_name,
        "role": user.role,
        "email": user.email,
        "is_student_verified": user.is_student_verified,
        "credit_balance_paise": user.credit_balance_paise,
        "drop_point": user.drop_point,
    }


@router.post("/otp/send")
def send_phone_otp(body: PhoneOtpRequest):
    digits = re.sub(r"\D", "", body.phone)
    if not re.match(r"^[6-9]\d{9}$", digits):
        raise HTTPException(status_code=400, detail="Enter a valid 10-digit Indian mobile number (starting with 6-9).")
    return issue_otp(digits, purpose="login")


@router.post("/otp/verify")
def verify_phone_otp(body: PhoneOtpVerify, db: Session = Depends(get_db)):
    digits = re.sub(r"\D", "", body.phone)
    if not verify_otp_code(digits, body.code, purpose="login"):
        raise HTTPException(status_code=400, detail="Invalid or expired OTP code.")

    user = db.scalar(select(User).where(User.phone == digits))
    if not user:
        user = User(
            id=f"usr_{uuid.uuid4().hex[:10]}",
            phone=digits,
            full_name=(body.full_name or "Campus Student").strip()[:120],
            role="student",
            drop_point="Hostel Block A",
        )
        db.add(user)
        db.commit()
        db.refresh(user)

    token = create_session(user)
    return {"token": token, "user": _serialize_user(user)}


@router.post("/demo-login")
def demo_login(body: DemoLoginRequest, db: Session = Depends(get_db)):
    role = body.role.lower().strip()
    if role not in DEMO_USERS:
        raise HTTPException(status_code=400, detail="Invalid demo role")
    demo = DEMO_USERS[role]
    user = db.get(User, demo["id"])
    if not user:
        raise HTTPException(status_code=404, detail="Demo user missing — run Reset demo.")
    token = create_session(user)
    return {"token": token, "user": _serialize_user(user)}


@router.get("/me")
def get_me(user: User = Depends(get_current_user)):
    return {"user": _serialize_user(user)}


@router.post("/student/email/send")
def send_college_email_otp(body: CollegeEmailOtpRequest, user: User = Depends(get_current_user)):
    email = body.email.strip().lower()
    if not re.match(r"^[^\s@]+@[^\s@]+\.(edu|edu\.in|ac\.in)$", email):
        raise HTTPException(status_code=400, detail="Enter a valid college email (.edu, .edu.in, or .ac.in).")
    return issue_otp(email, purpose="student_email")


@router.post("/student/email/verify")
def verify_college_email_otp(
    body: CollegeEmailOtpVerify,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    email = body.email.strip().lower()
    if not verify_otp_code(email, body.code, purpose="student_email"):
        raise HTTPException(status_code=400, detail="Invalid or expired college email OTP.")
    user.email = email
    user.is_student_verified = True
    db.add(StudentVerification(
        id=f"ver_{uuid.uuid4().hex[:10]}",
        user_id=user.id,
        method="college_email",
        college_email=email,
        status="verified",
        reviewer_note="Auto-verified via college email OTP",
        reviewed_at=datetime.now(timezone.utc),
    ))
    db.commit()
    db.refresh(user)
    return {"user": _serialize_user(user), "message": "Student verified — 10% discount unlocked!"}


@router.post("/student/id-upload")
async def upload_student_id(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    safe_name = re.sub(r"[^a-zA-Z0-9._-]", "_", file.filename or "student_id.jpg")[:120]
    ver = StudentVerification(
        id=f"ver_{uuid.uuid4().hex[:10]}",
        user_id=user.id,
        method="id_card",
        college_email=user.email,
        id_card_filename=safe_name,
        status="pending",
    )
    db.add(ver)
    db.commit()
    return {
        "verification_id": ver.id,
        "status": ver.status,
        "filename": safe_name,
        "message": "ID card uploaded (demo metadata only, no personal files stored externally). Awaiting admin approval.",
    }
