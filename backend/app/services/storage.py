import hashlib
import io
import uuid
from pathlib import Path
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError
import pydicom
from fastapi import HTTPException, UploadFile
from app.core.config import settings

ALLOWED_TYPES = {"image/jpeg", "image/png", "application/dicom", "application/octet-stream"}


def _decode_dicom(data: bytes) -> Image.Image:
    ds = pydicom.dcmread(io.BytesIO(data))
    if getattr(ds, "Modality", "") not in {"CR", "DX"}:
        raise ValueError("Only CR/DX chest radiographs are supported")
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
        image = ImageOps.exif_transpose(image).convert("L")
    except (UnidentifiedImageError, OSError, ValueError, pydicom.errors.InvalidDicomError) as exc:
        raise HTTPException(422, f"Unreadable or unsupported radiograph: {exc}")
    width, height = image.size
    if width < 128 or height < 128:
        raise HTTPException(422, "Image resolution is too low; minimum is 128×128")
    arr = np.asarray(image)
    if float(arr.std()) < 3:
        raise HTTPException(422, "Image has insufficient contrast for analysis")
    folder = settings.storage_root / "uploads" / study_id
    folder.mkdir(parents=True, exist_ok=True)
    key = f"uploads/{study_id}/{uuid.uuid4()}.png"
    image.save(settings.storage_root / key, format="PNG")
    return {"storage_key": key, "width": width, "height": height, "sha256": hashlib.sha256(data).hexdigest(), "media_type": "image/png"}


def safe_path(key: str) -> Path:
    root = settings.storage_root.resolve()
    path = (root / key).resolve()
    if root not in path.parents:
        raise HTTPException(404, "File not found")
    return path

