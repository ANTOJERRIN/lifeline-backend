from pydantic import BaseModel


class CreatePatientRequest(BaseModel):
    """Body for POST /patients — staff creates a new patient record."""
    name: str
    phone: str
    date_of_birth: str | None = None   # ISO date "YYYY-MM-DD" or omitted


class PatientResponse(BaseModel):
    """Returned whenever a patient record is surfaced to the caller."""
    id: str
    patient_code: str
    name: str
    phone: str
    date_of_birth: str | None
    created_at: str


class OtpRequestRequest(BaseModel):
    """Body for POST /patient/request-otp."""
    patient_code: str


class OtpRequestResponse(BaseModel):
    """Response for POST /patient/request-otp (demo mode — OTP in body)."""
    patient_code: str
    otp: str
    expires_in_minutes: int


class OtpVerifyRequest(BaseModel):
    """Body for POST /patient/verify-otp."""
    patient_code: str
    otp: str


class OtpVerifyResponse(BaseModel):
    """Response for POST /patient/verify-otp — contains the patient session JWT."""
    access_token: str
    token_type: str
    expires_in_minutes: int
