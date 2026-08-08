from typing import TypedDict


class PatientRecord(TypedDict):
    """Typed representation of a row from the `patients` table.

    patients columns (after Step 1 migration):
      id            UUID  (returned as str by Supabase Python client)
      patient_code  TEXT  -- e.g. "LFL-A1B2C3", system-generated
      name          TEXT
      phone         TEXT
      date_of_birth DATE  -- nullable, ISO date string or None
      created_by    BIGINT FK → users.id -- nullable
      created_at    TIMESTAMPTZ
    """
    id: str
    patient_code: str
    name: str
    phone: str
    date_of_birth: str | None
    created_by: int | None
    created_at: str
