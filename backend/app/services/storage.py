import hashlib
import io
import uuid
from pathlib import Path
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError
import pydicom
from fastapi import HTTPException, UploadFile
from starlette.concurrency import run_in_threadpool
from app.core.config import settings
from app.ml.validation import UnsupportedMedicalImage, ValidationModelUnavailable, validator

ALLOWED_TYPES = {"image/jpeg", "image/png", "application/dicom", "application/octet-stream"}


def _basic_quality_checks(image: Image.Image, *, is_dicom: bool) -> Image.Image:
    image = ImageOps.exif_transpose(image)
    if not is_dicom and image.mode in {"RGB", "RGBA"}:
        rgb = np.asarray(image.convert("RGB").resize((256, 256)), dtype=np.int16)
        channel_spread = rgb.max(axis=2) - rgb.min(axis=2)
        if float(channel_spread.mean()) > 8 and float((channel_spread > 20).mean()) > 0.10:
            raise HTTPException(
                422,
                "Image rejected: color photographs, screenshots, and illustrations are not supported. Upload a grayscale frontal chest X-ray.",
            )

    grayscale = image.convert("L")
    width, height = grayscale.size
    if width < 128 or height < 128:
        raise HTTPException(422, "Image resolution is too low; minimum is 128×128")
    aspect_ratio = width / height
    if aspect_ratio < 0.55 or aspect_ratio > 1.65:
        raise HTTPException(422, "Image rejected: dimensions are not plausible for a frontal chest radiograph.")

    pixels = np.asarray(grayscale)
    low, high = np.percentile(pixels, (1, 99))
    clipped_fraction = float(((pixels <= 3) | (pixels >= 252)).mean())
    if float(pixels.std()) < 8 or float(high - low) < 30 or clipped_fraction > 0.98:
        raise HTTPException(
            422,
            "Image rejected: the image is blank or has insufficient usable radiographic contrast.",
        )
    return grayscale


def _decode_dicom(data: bytes) -> Image.Image:
    ds = pydicom.dcmread(io.BytesIO(data))
    if getattr(ds, "Modality", "") not in {"CR", "DX"}:
        raise ValueError("Only CR/DX chest radiographs are supported")
    body_part = str(getattr(ds, "BodyPartExamined", "")).strip().upper()
    if body_part and body_part not in {"CHEST", "THORAX", "CHEST ABDOMEN"}:
        raise ValueError(f"DICOM body part '{body_part}' is not supported; CHEST is required")
    view = str(getattr(ds, "ViewPosition", "")).strip().upper()
    if view and view not in {"AP", "PA"}:
        raise ValueError(f"DICOM view '{view}' is not supported; a frontal AP/PA view is required")
    array = ds.pixel_array.astype(np.float32)
    if getattr(ds, "PhotometricInterpretation", "") == "MONOCHROME1":
        array = array.max() - array
    span = float(np.ptp(array))
    if span <= 0:
        raise ValueError("Image has no usable contrast")
    array = ((array - array.min()) / span * 255).astype(np.uint8)
    return Image.fromarray(array, mode="L")


async def validate_and_store(file: UploadFile, study_id: str) -> dict:
    data = await file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(413, f"File exceeds {settings.max_upload_mb} MB")
    if len(data) < 1024:
        raise HTTPException(422, "Image file is empty or too small")
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(415, "Only JPEG, PNG, and DICOM radiographs are accepted")
    try:
        is_dicom = file.content_type == "application/dicom" or (data[:128] and data[128:132] == b"DICM")
        image = _decode_dicom(data) if is_dicom else Image.open(io.BytesIO(data))
        image.load()
        image = _basic_quality_checks(image, is_dicom=is_dicom)
    except (UnidentifiedImageError, OSError, ValueError, pydicom.errors.InvalidDicomError) as exc:
        raise HTTPException(422, f"Unreadable or unsupported radiograph: {exc}")
    width, height = image.size
    try:
        anatomy = await run_in_threadpool(validator.validate, image)
    except UnsupportedMedicalImage as exc:
        raise HTTPException(
            422,
            f"{exc} Upload a frontal CR/DX chest X-ray; photographs, documents, CT/MRI slices, and blank/noise images are unsupported.",
        ) from exc
    except ValidationModelUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc
    folder = settings.storage_root / "uploads" / study_id
    folder.mkdir(parents=True, exist_ok=True)
    key = f"uploads/{study_id}/{uuid.uuid4()}.png"
    image.save(settings.storage_root / key, format="PNG")
    return {
        "storage_key": key,
        "width": width,
        "height": height,
        "sha256": hashlib.sha256(data).hexdigest(),
        "media_type": "image/png",
        "validation": {
            "model": anatomy.model,
            "left_lung_fraction": anatomy.left_lung_fraction,
            "right_lung_fraction": anatomy.right_lung_fraction,
            "lung_centroid_separation": anatomy.lung_centroid_separation,
        },
    }


def safe_path(key: str) -> Path:
    root = settings.storage_root.resolve()
    path = (root / key).resolve()
    if root not in path.parents:
        raise HTTPException(404, "File not found")
    return path

