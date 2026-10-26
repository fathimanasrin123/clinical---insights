import enum
import uuid
from datetime import datetime, timezone
from sqlalchemy import Boolean, DateTime, Enum, Float, ForeignKey, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base


def uuid4() -> str:
    return str(uuid.uuid4())


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Role(str, enum.Enum):
    admin = "admin"
    doctor = "doctor"
    student = "student"


class StudyStatus(str, enum.Enum):
    uploaded = "uploaded"
    processing = "processing"
    completed = "completed"
    failed = "failed"


class BodyPart(str, enum.Enum):
    chest = "chest"
    ribs = "ribs"
    shoulder = "shoulder"
    clavicle = "clavicle"
    humerus = "humerus"
    elbow = "elbow"
    forearm = "forearm"
    wrist = "wrist"
    hand = "hand"
    finger = "finger"
    pelvis_hip = "pelvis_hip"
    femur = "femur"
    knee = "knee"
    lower_leg = "lower_leg"
    ankle = "ankle"
    foot = "foot"
    cervical_spine = "cervical_spine"
    thoracic_spine = "thoracic_spine"
    lumbar_spine = "lumbar_spine"
    skull = "skull"
    abdomen = "abdomen"


class ReviewStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(160))
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[Role] = mapped_column(Enum(Role), default=Role.student, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    studies = relationship("ImagingStudy", back_populates="owner")


class Patient(Base):
    __tablename__ = "patients"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid4)
    reference_code: Mapped[str] = mapped_column(String(80), unique=True, index=True)
    display_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ImagingStudy(Base):
    __tablename__ = "imaging_studies"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid4)
    reference_number: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    patient_id: Mapped[str | None] = mapped_column(ForeignKey("patients.id"), nullable=True)
    modality: Mapped[str] = mapped_column(String(20), default="CR")
    # Stored as text so new routing categories do not require a database enum
    # migration. API validation still constrains this value to BodyPart.
    body_part: Mapped[str] = mapped_column(String(40), default=BodyPart.chest.value, index=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[StudyStatus] = mapped_column(Enum(StudyStatus), default=StudyStatus.uploaded, index=True)
    review_status: Mapped[ReviewStatus] = mapped_column(Enum(ReviewStatus), default=ReviewStatus.pending, index=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
    owner = relationship("User", back_populates="studies")
    images = relationship("MedicalImage", back_populates="study", cascade="all, delete-orphan")
    jobs = relationship("AnalysisJob", back_populates="study", cascade="all, delete-orphan")
    predictions = relationship("AIPrediction", back_populates="study", cascade="all, delete-orphan")
    reports = relationship("ClinicalReport", back_populates="study", cascade="all, delete-orphan")
    reviews = relationship("ClinicalReview", back_populates="study", cascade="all, delete-orphan")


class MedicalImage(Base):
    __tablename__ = "medical_images"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid4)
    study_id: Mapped[str] = mapped_column(ForeignKey("imaging_studies.id"), index=True)
    original_name: Mapped[str] = mapped_column(String(255))
    storage_key: Mapped[str] = mapped_column(String(500), unique=True)
    media_type: Mapped[str] = mapped_column(String(100))
    width: Mapped[int] = mapped_column(Integer)
    height: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    study = relationship("ImagingStudy", back_populates="images")


class AnalysisJob(Base):
    __tablename__ = "analysis_jobs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid4)
    study_id: Mapped[str] = mapped_column(ForeignKey("imaging_studies.id"), index=True)
    status: Mapped[StudyStatus] = mapped_column(Enum(StudyStatus), default=StudyStatus.processing)
    model_name: Mapped[str] = mapped_column(String(160))
    model_version: Mapped[str] = mapped_column(String(80))
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    study = relationship("ImagingStudy", back_populates="jobs")


class AIPrediction(Base):
    __tablename__ = "ai_predictions"
    __table_args__ = (UniqueConstraint("study_id", "label", name="uq_study_label"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid4)
    study_id: Mapped[str] = mapped_column(ForeignKey("imaging_studies.id"), index=True)
    label: Mapped[str] = mapped_column(String(100))
    score: Mapped[float] = mapped_column(Float)
    threshold: Mapped[float] = mapped_column(Float)
    is_positive: Mapped[bool] = mapped_column(Boolean, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    study = relationship("ImagingStudy", back_populates="predictions")


class ImageAnnotation(Base):
    __tablename__ = "image_annotations"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid4)
    study_id: Mapped[str] = mapped_column(ForeignKey("imaging_studies.id"), index=True)
    prediction_label: Mapped[str] = mapped_column(String(100))
    heatmap_key: Mapped[str] = mapped_column(String(500))
    overlay_key: Mapped[str] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ClinicalReport(Base):
    __tablename__ = "clinical_reports"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid4)
    study_id: Mapped[str] = mapped_column(ForeignKey("imaging_studies.id"), index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    observations: Mapped[str] = mapped_column(Text)
    specialty: Mapped[str] = mapped_column(String(160))
    generated_by_ai: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    study = relationship("ImagingStudy", back_populates="reports")


class ClinicalReview(Base):
    __tablename__ = "clinical_reviews"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid4)
    study_id: Mapped[str] = mapped_column(ForeignKey("imaging_studies.id"), index=True)
    reviewer_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    decision: Mapped[ReviewStatus] = mapped_column(Enum(ReviewStatus))
    comments: Mapped[str | None] = mapped_column(Text, nullable=True)
    report_text: Mapped[str] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    study = relationship("ImagingStudy", back_populates="reviews")


class SpecialtyRule(Base):
    __tablename__ = "specialty_rules"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid4)
    finding: Mapped[str] = mapped_column(String(100), unique=True)
    specialty: Mapped[str] = mapped_column(String(160))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uuid4)
    actor_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(120), index=True)
    entity_type: Mapped[str] = mapped_column(String(80))
    entity_id: Mapped[str | None] = mapped_column(String(80), nullable=True)
    details: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)

