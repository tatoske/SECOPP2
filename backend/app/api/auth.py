from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session
from app.core.security import create_access_token, get_current_user, hash_password, verify_password
from app.infrastructure.database.models import Company, User
from app.infrastructure.database.session import get_db

router = APIRouter(prefix="/api/auth", tags=["auth"])


class RegisterRequest(BaseModel):
    company_name: str
    nit: str
    full_name: str
    email: EmailStr
    password: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    company_name: str
    user_name: str


@router.post("/register", response_model=TokenResponse)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == payload.email).first():
        raise HTTPException(status_code=400, detail="El correo ya está registrado")
    if db.query(Company).filter(Company.nit == payload.nit).first():
        raise HTTPException(status_code=400, detail="El NIT ya está registrado")

    company = Company(name=payload.company_name, nit=payload.nit)
    db.add(company)
    db.flush()

    user = User(
        company_id=company.id,
        email=payload.email,
        full_name=payload.full_name,
        hashed_password=hash_password(payload.password),
        is_admin=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(user.id, company.id)
    return TokenResponse(access_token=token, company_name=company.name, user_name=user.full_name)


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Correo o contraseña incorrectos")

    token = create_access_token(user.id, user.company_id)
    return TokenResponse(
        access_token=token,
        company_name=user.company.name,
        user_name=user.full_name,
    )


class AiConfigIn(BaseModel):
    ai_provider: str = "gemini"
    ai_api_key: str = ""


@router.get("/ai-config")
def get_ai_config(user: User = Depends(get_current_user)):
    key = user.company.ai_api_key or ""
    masked = f"{key[:4]}...{key[-4:]}" if len(key) > 8 else ("Configurada" if key else "")
    return {"ai_provider": user.company.ai_provider, "has_key": bool(key), "masked_key": masked}


@router.put("/ai-config")
def update_ai_config(
    payload: AiConfigIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user.company.ai_provider = payload.ai_provider
    if payload.ai_api_key.strip():
        user.company.ai_api_key = payload.ai_api_key.strip()
    db.commit()
    return {"status": "updated", "ai_provider": user.company.ai_provider, "has_key": bool(user.company.ai_api_key)}
