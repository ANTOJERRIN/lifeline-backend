from typing import TypedDict


class UserRecord(TypedDict):
    """Typed representation of a row from the `users` table.

    users columns (after Step 1 migration):
      id            BIGINT
      email         TEXT
      name          TEXT
      password_hash TEXT
      role          TEXT  -- 'doctor' | 'clerk'
      created_at    TIMESTAMPTZ (Supabase default)
    """
    id: int
    email: str
    name: str
    password_hash: str
    role: str
