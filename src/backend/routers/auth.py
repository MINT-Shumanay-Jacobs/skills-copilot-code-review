"""
Authentication endpoints for the High School Management System API
"""

from datetime import datetime, timedelta, timezone
from hashlib import sha256
from secrets import token_urlsafe

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel

from ..database import teacher_sessions_collection, teachers_collection, verify_password

router = APIRouter(
    prefix="/auth",
    tags=["auth"]
)

SESSION_COOKIE = "teacher_session"
SESSION_DURATION = timedelta(hours=8)


class Credentials(BaseModel):
    username: str
    password: str


class TeacherProfile(BaseModel):
    username: str
    display_name: str
    role: str


def session_key(token: str) -> str:
    return sha256(token.encode()).hexdigest()


def require_same_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if origin is not None and origin != f"{request.url.scheme}://{request.url.netloc}":
        raise HTTPException(status_code=403, detail="Request not allowed")


def require_teacher(request: Request) -> TeacherProfile:
    require_same_origin(request)
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        session = teacher_sessions_collection.find_one({
            "_id": session_key(token),
            "expires_at": {"$gt": datetime.now(timezone.utc)},
        })
        if session:
            teacher = teachers_collection.find_one({"_id": session["username"]})
            if teacher:
                return TeacherProfile.model_validate(teacher)
    raise HTTPException(status_code=401, detail="Sign in required")


def revoke_session(request: Request) -> None:
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        teacher_sessions_collection.delete_one({"_id": session_key(token)})


@router.post("/login", dependencies=[Depends(require_same_origin)])
def login(credentials: Credentials, request: Request, response: Response) -> TeacherProfile:
    """Verify credentials and issue an expiring teacher session cookie."""
    teacher = teachers_collection.find_one({"_id": credentials.username})
    if not teacher or not verify_password(teacher.get("password", ""), credentials.password):
        raise HTTPException(
            status_code=401, detail="Invalid username or password")

    profile = TeacherProfile.model_validate(teacher)
    revoke_session(request)
    token = token_urlsafe(32)
    teacher_sessions_collection.insert_one({
        "_id": session_key(token),
        "username": profile.username,
        "expires_at": datetime.now(timezone.utc) + SESSION_DURATION,
    })
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=int(SESSION_DURATION.total_seconds()),
        httponly=True,
        secure=request.url.scheme == "https",
        samesite="strict",
    )
    response.headers["Cache-Control"] = "no-store"
    return profile


@router.get("/check-session")
def check_session(response: Response, teacher: TeacherProfile = Depends(require_teacher)) -> TeacherProfile:
    """Return the current teacher profile for a valid session cookie."""
    response.headers["Cache-Control"] = "no-store"
    return teacher


@router.post("/logout", status_code=204, dependencies=[Depends(require_same_origin)])
def logout(request: Request, response: Response) -> None:
    """Revoke the current session and clear its cookie."""
    revoke_session(request)
    response.delete_cookie(
        SESSION_COOKIE, httponly=True, secure=request.url.scheme == "https", samesite="strict"
    )
