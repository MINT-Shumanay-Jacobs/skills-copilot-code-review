"""Public announcement feed and signed-in announcement management."""

from datetime import date, datetime, timezone
from re import fullmatch
from typing import Annotated, Literal

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, StringConstraints, field_validator, model_validator
from pymongo import ReturnDocument
from typing_extensions import Self

from ..database import announcements_collection
from .auth import require_teacher

router = APIRouter(prefix="/announcements", tags=["announcements"])
signed_in = [Depends(require_teacher)]


class AnnouncementInput(BaseModel):
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
    start_date: date | None = None
    expiration_date: date

    @field_validator("start_date", "expiration_date", mode="before")
    @classmethod
    def validate_date_format(cls, value: object) -> object:
        if value is not None and not (isinstance(value, str) and fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value)):
            raise ValueError("Use dates in YYYY-MM-DD format")
        return value

    @model_validator(mode="after")
    def validate_dates(self) -> Self:
        if self.start_date and self.start_date > self.expiration_date:
            raise ValueError("Expiration must be on or after the start date")
        return self


class Announcement(AnnouncementInput):
    id: str
    status: Literal["Active", "Scheduled", "Expired"]


def serialize_announcement(document: dict, today_iso: str) -> Announcement:
    if document["expiration_date"] < today_iso:
        status = "Expired"
    elif document.get("start_date") and document["start_date"] > today_iso:
        status = "Scheduled"
    else:
        status = "Active"
    return Announcement.model_validate({
        **document, "id": str(document["_id"]), "status": status,
    })


def utc_today() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def announcement_id(value: str) -> ObjectId:
    if not ObjectId.is_valid(value):
        raise HTTPException(status_code=404, detail="Announcement not found")
    return ObjectId(value)


@router.get("")
def list_active_announcements(response: Response) -> list[Announcement]:
    """List announcements visible today, using inclusive UTC calendar dates."""
    today = utc_today()
    query = {
        "expiration_date": {"$gte": today},
        "$or": [{"start_date": None}, {"start_date": {"$lte": today}}],
    }
    response.headers["Cache-Control"] = "no-store"
    return [
        serialize_announcement(document, today)
        for document in announcements_collection.find(query).sort("_id", -1)
    ]


@router.get("/manage", dependencies=signed_in)
def list_all_announcements(response: Response) -> list[Announcement]:
    """List active, scheduled, and expired announcements for management."""
    today = utc_today()
    response.headers["Cache-Control"] = "no-store"
    return [
        serialize_announcement(document, today)
        for document in announcements_collection.find().sort("_id", -1)
    ]


@router.post("", status_code=201, dependencies=signed_in)
def create_announcement(announcement: AnnouncementInput) -> Announcement:
    """Create an announcement with a required expiration date."""
    document = announcement.model_dump(mode="json")
    document["_id"] = announcements_collection.insert_one(document).inserted_id
    return serialize_announcement(document, utc_today())


@router.put("/{id}", dependencies=signed_in)
def update_announcement(id: str, announcement: AnnouncementInput) -> Announcement:
    """Replace the message and dates of an existing announcement."""
    document = announcements_collection.find_one_and_update(
        {"_id": announcement_id(id)},
        {"$set": announcement.model_dump(mode="json")},
        return_document=ReturnDocument.AFTER,
    )
    if document is None:
        raise HTTPException(status_code=404, detail="Announcement not found")
    return serialize_announcement(document, utc_today())


@router.delete("/{id}", status_code=204, dependencies=signed_in)
def delete_announcement(id: str) -> None:
    """Delete an existing announcement."""
    result = announcements_collection.delete_one({"_id": announcement_id(id)})
    if not result.deleted_count:
        raise HTTPException(status_code=404, detail="Announcement not found")
