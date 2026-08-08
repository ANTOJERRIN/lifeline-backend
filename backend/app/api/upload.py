import shutil
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, Depends

from app.ai.ocr_manager import extract_text
from app.ai.ai_manager import extract_medical_data
from app.ai.parser import parse_ai_response, AIResponseError
from app.ai.validator import validate_medical_record
from app.auth.security import require_staff, get_current_user
from app.patients.service import get_patient_by_id
from app.services.medical_record_service import (
    get_record_by_hash,
    get_all_medical_records,
    resolve_patient_id,
    save_medical_record,
)
from app.services.audit_service import write_access_log
from app.utils.hash import generate_report_hash

router = APIRouter()


@router.post("/upload")
async def upload_report(
    patient_id: str = Form(..., description="UUID of the patient this report belongs to"),
    file: UploadFile = File(...),
    current_user: dict = Depends(require_staff),
):
    """Upload a medical report for a specific patient.

    Accessible by: doctor, clerk.
    Runs the full OCR → AI extraction → structured record pipeline.
    Deduplicates against existing records for the same patient.
    """
    # Validate patient exists before running expensive OCR
    patient = get_patient_by_id(patient_id)
    if patient is None:
        raise HTTPException(status_code=404, detail="Patient not found")

    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename is missing.")

    allowed_extensions = {".pdf", ".png", ".jpg", ".jpeg"}
    suffix = Path(file.filename).suffix.lower()
    if suffix not in allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail="Only PDF, PNG, JPG and JPEG files are supported.",
        )

    upload_dir = Path("uploads")
    upload_dir.mkdir(exist_ok=True)
    file_path = upload_dir / file.filename

    try:
        # Persist file locally for OCR
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        # OCR — unchanged pipeline
        text = extract_text(str(file_path))
        if not text.strip():
            raise HTTPException(
                status_code=400,
                detail="Unable to extract readable text from the uploaded report.",
            )

        # Deduplication — now keyed on patient_id
        report_hash = generate_report_hash(text)
        existing_record = get_record_by_hash(patient_id, report_hash)
        if existing_record:
            return {
                "message": "Duplicate report detected.",
                "record": existing_record,
            }

        # AI extraction — unchanged pipeline
        try:
            ai_response = extract_medical_data(text)
            parsed = parse_ai_response(ai_response)
            record = validate_medical_record(parsed)
        except AIResponseError as e:
            raise HTTPException(status_code=400, detail=str(e))
        except Exception as e:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid medical data extracted: {e}",
            )

        # Persist to Supabase with new ownership fields
        data = record.model_dump()
        data["report_hash"] = report_hash
        data["patient_id"] = patient_id
        data["uploaded_by"] = current_user["user_id"]

        saved_record = save_medical_record(data)

        # Audit: record every successful upload against the actor and patient.
        # write_access_log swallows its own exceptions — cannot crash the upload.
        write_access_log(
            actor_role=current_user["role"],
            action="record_uploaded",
            actor_user_id=current_user["user_id"],
            patient_id=patient_id,
            metadata={
                "record_id": saved_record["id"],
                "report_hash": report_hash,
            },
        )

        return saved_record

    finally:
        if file_path.exists():
            file_path.unlink()


@router.get("/medical-records")
async def get_medical_records(
    patient_id: str | None = None,
    current_user: dict = Depends(get_current_user),
):
    """Retrieve medical records.

    - Patient token: returns the authenticated patient's own records.
      The patient_id query parameter is ignored.
    - Doctor token: patient_id query parameter is required.
      The doctor must hold an approved consent for the patient.
    - Clerk token: 403 — clerks cannot read records.
    """
    resolved_patient_id = resolve_patient_id(current_user, patient_id)
    return get_all_medical_records(resolved_patient_id)
