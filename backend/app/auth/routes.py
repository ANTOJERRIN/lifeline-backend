from fastapi import APIRouter, Depends, HTTPException, Request

from app.auth.schemas import LoginRequest, RegisterRequest, TokenResponse
from app.auth.security import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.database.supabase import supabase
from app.utils.limiter import limiter

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register")
def register(user: RegisterRequest):

    # Check if email already exists
    existing = (
        supabase.table("users")
        .select("*")
        .eq("email", user.email)
        .execute()
    )

    if existing.data:
        raise HTTPException(
            status_code=400,
            detail="Email already registered"
        )

    # Doctor: validate med_reg_no against registry
    if user.role == "doctor":
        if not user.med_reg_no:
            raise HTTPException(
                status_code=400,
                detail="med_reg_no is required for doctors"
            )
        reg = (
            supabase.table("medical_registry")
            .select("reg_no, claimed")
            .eq("reg_no", user.med_reg_no)
            .limit(1)
            .execute()
        )
        if not reg.data:
            raise HTTPException(
                status_code=400,
                detail="Invalid med_reg_no"
            )
        if reg.data[0]["claimed"]:
            raise HTTPException(
                status_code=400,
                detail="med_reg_no already claimed"
            )
        # Mark as claimed
        supabase.table("medical_registry").update(
            {"claimed": True}
        ).eq("reg_no", user.med_reg_no).execute()

    # Build insert payload — only include optional fields when provided
    insert_payload: dict = {
        "email": user.email,
        "password_hash": hash_password(user.password),
        "name": user.name,
        "role": user.role,
    }
    if user.specialization is not None:
        insert_payload["specialization"] = user.specialization
    if user.med_reg_no is not None:
        insert_payload["med_reg_no"] = user.med_reg_no
    if user.phone is not None:
        insert_payload["phone"] = user.phone

    # Insert user
    result = (
        supabase.table("users")
        .insert(insert_payload)
        .execute()
    )

    return {
        "message": "User registered successfully",
        "user": result.data
    }


@router.post("/login", response_model=TokenResponse)
@limiter.limit("10/minute")
def login(request: Request, user: LoginRequest):

    # Find user by email
    result = (
        supabase.table("users")
        .select("*")
        .eq("email", user.email)
        .execute()
    )

    if not result.data:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    db_user = result.data[0]

    # Verify password
    if not verify_password(user.password, db_user["password_hash"]):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    # Create JWT
    token = create_access_token(
        {
            "sub": db_user["email"],
            "user_id": db_user["id"],
            "role": db_user["role"]
        }
    )

    return {
        "access_token": token,
        "token_type": "bearer"
    }


@router.get("/verify-registration")
def verify_registration(med_reg_no: str):
    """Public endpoint — check whether a medical registration number is valid and unclaimed.

    Used by the frontend register form to give instant feedback before submit.
    Returns: {"valid": bool, "reason": str | null}
    """
    reg = (
        supabase.table("medical_registry")
        .select("reg_no, claimed")
        .eq("reg_no", med_reg_no)
        .limit(1)
        .execute()
    )
    if not reg.data:
        return {"valid": False, "reason": "Registration number not found"}
    if reg.data[0]["claimed"]:
        return {"valid": False, "reason": "Registration number already claimed"}
    return {"valid": True, "reason": None}


@router.get("/me")
def get_me(current_user=Depends(get_current_user)):
    payload = dict(current_user)

    # For doctors, enrich the payload with profile fields not stored in the JWT
    if current_user.get("role") == "doctor" and current_user.get("user_id"):
        row = (
            supabase.table("users")
            .select("specialization, phone")
            .eq("id", current_user["user_id"])
            .limit(1)
            .execute()
        )
        if row.data:
            payload["specialization"] = row.data[0].get("specialization")
            payload["phone"] = row.data[0].get("phone")

    return {
        "message": "Authenticated successfully",
        "user": payload
    }
