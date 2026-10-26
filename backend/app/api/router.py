import io
import uuid
from datetime import datetime, timezone
from pathlib import Path
from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import extract, func, select
from sqlalchemy.orm import Session
from app.api.deps import assert_study_access, current_user, require_roles
from app.core.config import settings
from app.core.security import create_access_token, hash_password, verify_password
from app.db.session import get_db
from app.ml.inference import MODEL_ID, MODEL_VERSION, ModelUnavailable, engine
from app.ml.mura_inference import mura_engine
from app.ml.registry import capability_for, registry_payload
from app.models import AIPrediction, AnalysisJob, AuditLog, BodyPart, ClinicalReport, ClinicalReview, ImageAnnotation, ImagingStudy, MedicalImage, Patient, ReviewStatus, Role, StudyStatus, User
from app.schemas.api import LoginRequest, ReviewCreate, ReviewOut, StudyCreate, StudyDetail, StudyOut, UserCreate, UserOut, UserUpdate
from app.services.audit import log_event
from app.services.reports import observation_text, render_pdf, specialty_for
from app.services.storage import safe_path, validate_and_store

router = APIRouter()


def study_or_404(db: Session, study_id: str, user: User) -> ImagingStudy:
    study = db.get(ImagingStudy, study_id)
    if not study:
        raise HTTPException(404, "Study not found")
    assert_study_access(study, user)
    return study


@router.post("/auth/login", response_model=UserOut)
def login(payload: LoginRequest, response: Response, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(func.lower(User.email) == payload.email.lower()))
    if not user or not verify_password(payload.password, user.password_hash) or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password")
    token = create_access_token(user.id, user.role.value)
    response.set_cookie("access_token", token, httponly=True, secure=settings.cookie_secure, samesite="lax", max_age=settings.access_token_expire_minutes * 60)
    log_event(db, "auth.login", "user", user.id, user)
    db.commit()
    return user


@router.post("/auth/logout", status_code=204)
def logout(response: Response, user: User = Depends(current_user), db: Session = Depends(get_db)):
    response.delete_cookie("access_token")
    log_event(db, "auth.logout", "user", user.id, user)
    db.commit()


@router.get("/auth/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return user


@router.post("/studies", response_model=StudyOut, status_code=201)
def create_study(payload: StudyCreate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    patient = None
    if payload.patient_reference:
        patient = db.scalar(select(Patient).where(Patient.reference_code == payload.patient_reference))
        if not patient:
            patient = Patient(reference_code=payload.patient_reference)
            db.add(patient)
            db.flush()
    ref = f"XR-{datetime.now(timezone.utc):%Y%m%d}-{uuid.uuid4().hex[:6].upper()}"
    study = ImagingStudy(reference_number=ref, owner_id=user.id, patient_id=patient.id if patient else None, modality=payload.modality, body_part=payload.body_part.value, notes=payload.notes)
    db.add(study)
    db.flush()
    log_event(db, "study.create", "study", study.id, user, reference=ref, body_part=payload.body_part.value)
    db.commit()
    db.refresh(study)
    return study


@router.get("/studies", response_model=list[StudyOut])
def list_studies(q: str | None = None, status_filter: StudyStatus | None = None, offset: int = 0, limit: int = 25, user: User = Depends(current_user), db: Session = Depends(get_db)):
    stmt = select(ImagingStudy).order_by(ImagingStudy.created_at.desc()).offset(offset).limit(min(limit, 100))
    if user.role == Role.student:
        stmt = stmt.where(ImagingStudy.owner_id == user.id)
    if q:
        stmt = stmt.where(ImagingStudy.reference_number.ilike(f"%{q}%"))
    if status_filter:
        stmt = stmt.where(ImagingStudy.status == status_filter)
    return list(db.scalars(stmt))


@router.get("/studies/{study_id}", response_model=StudyDetail)
def get_study(study_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return study_or_404(db, study_id, user)


@router.post("/studies/{study_id}/images", status_code=201)
async def upload_image(study_id: str, file: UploadFile = File(...), user: User = Depends(current_user), db: Session = Depends(get_db)):
    study = study_or_404(db, study_id, user)
    if study.images:
        raise HTTPException(409, "This study already has an image")
    stored = await validate_and_store(file, study.id, BodyPart(study.body_part))
    validation = stored.pop("validation")
    image = MedicalImage(study_id=study.id, original_name=Path(file.filename or "radiograph").name, **stored)
    db.add(image)
    log_event(db, "image.upload", "study", study.id, user, sha256=stored["sha256"], validation=validation)
    db.commit()
    region_name = capability_for(study.body_part).display_name
    return {"id": image.id, "width": image.width, "height": image.height, "validation": validation, "message": f"{region_name} radiograph anatomy validated and stored"}


@router.post("/studies/{study_id}/analyze", status_code=202)
def analyze(study_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    study = study_or_404(db, study_id, user)
    if not study.images:
        raise HTTPException(409, "Upload a validated radiograph first")
    capability = capability_for(study.body_part)
    if not capability.analysis_available:
        raise HTTPException(
            409,
            f"{capability.display_name} anatomy was validated, but no verified pathology model is configured for this region. No diagnostic prediction was generated.",
        )
    model_name = capability.pathology_model or MODEL_ID
    model_version = MODEL_VERSION if study.body_part == BodyPart.chest.value else "checkpoint-metadata"
    job = AnalysisJob(study_id=study.id, status=StudyStatus.processing, model_name=model_name, model_version=model_version)
    study.status = StudyStatus.processing
    study.error_message = None
    db.add(job)
    db.commit()
    try:
        if study.body_part == BodyPart.chest.value:
            result = engine.analyze(safe_path(study.images[0].storage_key))
        else:
            result = mura_engine.analyze(
                safe_path(study.images[0].storage_key),
                BodyPart(study.body_part),
            )
            job.model_version = mura_engine.version
        db.query(AIPrediction).filter(AIPrediction.study_id == study.id).delete()
        for row in result.predictions:
            db.add(AIPrediction(study_id=study.id, **row))
        out_dir = settings.storage_root / "generated" / study.id
        out_dir.mkdir(parents=True, exist_ok=True)
        heat_key = f"generated/{study.id}/heatmap.png"
        overlay_key = f"generated/{study.id}/overlay.png"
        from PIL import Image
        Image.fromarray(result.heatmap[:, :, ::-1]).save(settings.storage_root / heat_key)
        Image.fromarray(result.overlay[:, :, ::-1]).save(settings.storage_root / overlay_key)
        db.query(ImageAnnotation).filter(ImageAnnotation.study_id == study.id).delete()
        db.add(ImageAnnotation(study_id=study.id, prediction_label=result.target_label, heatmap_key=heat_key, overlay_key=overlay_key))
        db.flush()
        predictions = list(db.scalars(select(AIPrediction).where(AIPrediction.study_id == study.id)))
        positives = [p.label for p in predictions if p.is_positive]
        version = (db.scalar(select(func.max(ClinicalReport.version)).where(ClinicalReport.study_id == study.id)) or 0) + 1
        db.add(ClinicalReport(study_id=study.id, version=version, observations=observation_text(predictions), specialty=specialty_for(positives)))
        study.status = StudyStatus.completed
        job.status = StudyStatus.completed
        job.completed_at = datetime.now(timezone.utc)
        log_event(db, "analysis.complete", "study", study.id, user, model=model_name)
        db.commit()
    except ModelUnavailable as exc:
        study.status = StudyStatus.failed
        study.error_message = str(exc)
        job.status = StudyStatus.failed
        job.error_message = str(exc)
        job.completed_at = datetime.now(timezone.utc)
        log_event(db, "analysis.failed", "study", study.id, user, reason="model_unavailable")
        db.commit()
        raise HTTPException(503, str(exc))
    except Exception as exc:
        study.status = StudyStatus.failed
        study.error_message = "Analysis failed safely. No prediction was stored."
        job.status = StudyStatus.failed
        job.error_message = str(exc)
        job.completed_at = datetime.now(timezone.utc)
        db.commit()
        raise HTTPException(500, study.error_message)
    return {"job_id": job.id, "status": job.status, "study_id": study.id}


@router.get("/analysis/{job_id}")
def analysis_job(job_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    job = db.get(AnalysisJob, job_id)
    if not job:
        raise HTTPException(404, "Analysis job not found")
    study_or_404(db, job.study_id, user)
    return {"id": job.id, "study_id": job.study_id, "status": job.status, "model_name": job.model_name, "model_version": job.model_version, "error_message": job.error_message}


@router.get("/studies/{study_id}/predictions")
def predictions(study_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    study_or_404(db, study_id, user)
    return list(db.scalars(select(AIPrediction).where(AIPrediction.study_id == study_id).order_by(AIPrediction.score.desc())))


@router.get("/studies/{study_id}/media/{kind}")
def media(study_id: str, kind: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    study = study_or_404(db, study_id, user)
    if kind == "original" and study.images:
        path = safe_path(study.images[0].storage_key)
    else:
        annotation = db.scalar(select(ImageAnnotation).where(ImageAnnotation.study_id == study.id).order_by(ImageAnnotation.created_at.desc()))
        if not annotation or kind not in {"heatmap", "overlay"}:
            raise HTTPException(404, "Visualization not found")
        path = safe_path(annotation.heatmap_key if kind == "heatmap" else annotation.overlay_key)
    return FileResponse(path, media_type="image/png", headers={"Cache-Control": "private, no-store"})


@router.get("/studies/{study_id}/report")
def report(study_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    study = study_or_404(db, study_id, user)
    item = db.scalar(select(ClinicalReport).where(ClinicalReport.study_id == study.id).order_by(ClinicalReport.version.desc()))
    if not item:
        raise HTTPException(404, "Report not generated")
    return {"id": item.id, "version": item.version, "observations": item.observations, "specialty": item.specialty, "generated_by_ai": item.generated_by_ai, "status": study.review_status}


@router.get("/studies/{study_id}/report/pdf")
def report_pdf(study_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    study = study_or_404(db, study_id, user)
    item = db.scalar(select(ClinicalReport).where(ClinicalReport.study_id == study.id).order_by(ClinicalReport.version.desc()))
    if not item:
        raise HTTPException(404, "Report not generated")
    preds = list(db.scalars(select(AIPrediction).where(AIPrediction.study_id == study.id).order_by(AIPrediction.score.desc())))
    review = db.scalar(select(ClinicalReview).where(ClinicalReview.study_id == study.id).order_by(ClinicalReview.version.desc()))
    reviewer = db.get(User, review.reviewer_id).full_name if review else None
    annotation = db.scalar(select(ImageAnnotation).where(ImageAnnotation.study_id == study.id).order_by(ImageAnnotation.created_at.desc()))
    visualization = safe_path(annotation.overlay_key) if annotation else None
    return Response(render_pdf(study, item, preds, reviewer, visualization), media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="{study.reference_number}.pdf"'})


@router.post("/studies/{study_id}/reviews", response_model=ReviewOut, status_code=201)
def create_review(study_id: str, payload: ReviewCreate, doctor: User = Depends(require_roles(Role.doctor)), db: Session = Depends(get_db)):
    study = study_or_404(db, study_id, doctor)
    if study.status != StudyStatus.completed:
        raise HTTPException(409, "Only completed analyses can be reviewed")
    version = (db.scalar(select(func.max(ClinicalReview.version)).where(ClinicalReview.study_id == study.id)) or 0) + 1
    review = ClinicalReview(study_id=study.id, reviewer_id=doctor.id, decision=payload.decision, comments=payload.comments, report_text=payload.report_text, version=version)
    db.add(review)
    study.review_status = payload.decision
    report_version = (db.scalar(select(func.max(ClinicalReport.version)).where(ClinicalReport.study_id == study.id)) or 0) + 1
    previous = db.scalar(select(ClinicalReport).where(ClinicalReport.study_id == study.id).order_by(ClinicalReport.version.desc()))
    db.add(ClinicalReport(study_id=study.id, version=report_version, observations=payload.report_text, specialty=previous.specialty if previous else specialty_for([]), generated_by_ai=False))
    log_event(db, f"review.{payload.decision.value}", "study", study.id, doctor, version=version)
    db.commit()
    db.refresh(review)
    return review


@router.get("/studies/{study_id}/reviews", response_model=list[ReviewOut])
def list_reviews(study_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    study_or_404(db, study_id, user)
    return list(db.scalars(select(ClinicalReview).where(ClinicalReview.study_id == study_id).order_by(ClinicalReview.version.desc())))


@router.get("/dashboard/statistics")
def dashboard(user: User = Depends(current_user), db: Session = Depends(get_db)):
    scope = [] if user.role != Role.student else [ImagingStudy.owner_id == user.id]
    count = lambda *filters: db.scalar(select(func.count(ImagingStudy.id)).where(*scope, *filters)) or 0
    monthly_rows = db.execute(select(extract("year", ImagingStudy.created_at), extract("month", ImagingStudy.created_at), func.count(ImagingStudy.id)).where(*scope).group_by(extract("year", ImagingStudy.created_at), extract("month", ImagingStudy.created_at)).order_by(extract("year", ImagingStudy.created_at), extract("month", ImagingStudy.created_at))).all()
    modality_rows = db.execute(select(ImagingStudy.modality, func.count(ImagingStudy.id)).where(*scope).group_by(ImagingStudy.modality)).all()
    recent = list(db.scalars(select(ImagingStudy).where(*scope).order_by(ImagingStudy.created_at.desc()).limit(5)))
    return {"totals": {"uploaded": count(), "completed": count(ImagingStudy.status == StudyStatus.completed), "pending": count(ImagingStudy.status.in_([StudyStatus.uploaded, StudyStatus.processing])), "failed": count(ImagingStudy.status == StudyStatus.failed), "requiring_review": count(ImagingStudy.status == StudyStatus.completed, ImagingStudy.review_status == ReviewStatus.pending)}, "monthly": [{"month": f"{int(y):04d}-{int(m):02d}", "count": n} for y, m, n in monthly_rows], "modalities": [{"name": name, "value": value} for name, value in modality_rows], "recent": [StudyOut.model_validate(s) for s in recent]}


@router.get("/admin/users", response_model=list[UserOut])
def admin_users(admin: User = Depends(require_roles(Role.admin)), db: Session = Depends(get_db)):
    return list(db.scalars(select(User).order_by(User.created_at.desc())))


@router.post("/admin/users", response_model=UserOut, status_code=201)
def admin_create_user(payload: UserCreate, admin: User = Depends(require_roles(Role.admin)), db: Session = Depends(get_db)):
    if db.scalar(select(User).where(func.lower(User.email) == payload.email.lower())):
        raise HTTPException(409, "Email already exists")
    user = User(email=payload.email.lower(), full_name=payload.full_name, password_hash=hash_password(payload.password), role=payload.role)
    db.add(user); db.flush(); log_event(db, "user.create", "user", user.id, admin, role=user.role.value); db.commit(); db.refresh(user)
    return user


@router.patch("/admin/users/{user_id}", response_model=UserOut)
def admin_update_user(user_id: str, payload: UserUpdate, admin: User = Depends(require_roles(Role.admin)), db: Session = Depends(get_db)):
    target = db.get(User, user_id)
    if not target:
        raise HTTPException(404, "User not found")
    if payload.full_name is not None: target.full_name = payload.full_name
    if payload.role is not None: target.role = payload.role
    if payload.is_active is not None: target.is_active = payload.is_active
    if payload.password is not None: target.password_hash = hash_password(payload.password)
    log_event(db, "user.update", "user", target.id, admin); db.commit(); db.refresh(target)
    return target


@router.get("/admin/audit-logs")
def audit_logs(admin: User = Depends(require_roles(Role.admin)), db: Session = Depends(get_db)):
    return list(db.scalars(select(AuditLog).order_by(AuditLog.created_at.desc()).limit(200)))


@router.get("/model/info")
def model_info(user: User = Depends(current_user)):
    from app.ml.validation import VALIDATOR_ID, validator
    return {"name": MODEL_ID, "version": MODEL_VERSION, "weights": settings.model_weights, "labels": ["Atelectasis", "Consolidation", "Infiltration", "Pneumothorax", "Edema", "Emphysema", "Fibrosis", "Effusion", "Pneumonia", "Pleural Thickening", "Cardiomegaly", "Nodule", "Mass", "Hernia", "Lung Lesion", "Fracture", "Lung Opacity", "Enlarged Cardiomediastinum"], "status": "loaded" if engine.model is not None else ("error" if engine.error else "loads_on_first_analysis"), "error": engine.error, "input_validator": {"name": VALIDATOR_ID, "status": "loaded" if validator.model is not None else ("error" if validator.error else "loads_on_first_upload"), "error": validator.error}, "license": "Apache-2.0 (TorchXRayVision library; dataset terms apply)", "intended_use": "Research and educational chest-radiograph decision support only"}


@router.get("/models/registry")
def model_registry(user: User = Depends(current_user)):
    return registry_payload()

