from datetime import datetime
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from app.models.entities import BodyPart, Role, ReviewStatus, StudyStatus


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class UserOut(ORMModel):
    id: str
    email: str
    full_name: str
    role: Role
    is_active: bool
    created_at: datetime


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=160)
    password: str = Field(min_length=10, max_length=128)
    role: Role


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=160)
    role: Role | None = None
    is_active: bool | None = None
    password: str | None = Field(default=None, min_length=10, max_length=128)


class StudyCreate(BaseModel):
    modality: str = Field(default="CR", pattern="^(CR|DX)$")
    body_part: BodyPart = BodyPart.chest
    notes: str | None = Field(default=None, max_length=2000)
    patient_reference: str | None = Field(default=None, max_length=80)


class PredictionOut(ORMModel):
    label: str
    score: float
    threshold: float
    is_positive: bool


class StudyOut(ORMModel):
    id: str
    reference_number: str
    modality: str
    body_part: BodyPart
    notes: str | None
    status: StudyStatus
    review_status: ReviewStatus
    error_message: str | None
    created_at: datetime
    updated_at: datetime


class StudyDetail(StudyOut):
    predictions: list[PredictionOut] = []


class ReviewCreate(BaseModel):
    decision: ReviewStatus
    comments: str | None = Field(default=None, max_length=4000)
    report_text: str = Field(min_length=5, max_length=12000)


class ReviewOut(ORMModel):
    id: str
    reviewer_id: str
    decision: ReviewStatus
    comments: str | None
    report_text: str
    version: int
    created_at: datetime

