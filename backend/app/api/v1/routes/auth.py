from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.database import get_db
from app.core.security import create_access_token, get_password_hash, verify_password
from app.models.user import User
from app.schemas.auth import LoginRequest, OtpRequest, OtpVerifyRequest, Token
from app.schemas.user import UserCreate, UserResponse
from app.services.otp_service import generate_otp, send_otp_email, verify_otp

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/login", response_model=Token)
async def login(payload: LoginRequest, db: AsyncSession = Depends(get_db)):
    """Authenticate user and return JWT access token."""
    result = await db.execute(select(User).where(User.email == payload.email))
    user = result.scalar_one_or_none()

    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is disabled.",
        )

    token = create_access_token(data={"sub": str(user.id), "role": user.role})

    return Token(
        access_token=token,
        token_type="bearer",
        user_id=user.id,
        name=user.name,
        role=user.role,
    )


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: UserCreate, db: AsyncSession = Depends(get_db)):
    """Register a new teacher account."""
    result = await db.execute(select(User).where(User.email == payload.email))
    existing = result.scalar_one_or_none()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered.",
        )

    user = User(
        name=payload.name,
        email=payload.email,
        hashed_password=get_password_hash(payload.password),
        role="teacher",
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)):
    """Return current authenticated user."""
    return current_user


@router.post("/send-otp", status_code=200)
async def send_otp(
    payload: OtpRequest,
    db: AsyncSession = Depends(get_db),
):
    """Send a 6-digit OTP to a registered teacher's Gmail."""
    import logging
    logger = logging.getLogger(__name__)

    result = await db.execute(select(User).where(User.email == payload.email.lower()))
    user = result.scalar_one_or_none()

    if not user or not user.is_active:
        logger.warning(f"OTP requested for unregistered/inactive email: {payload.email}")
        # Return 200 even if not found (security: don't enumerate emails)
        return {"message": "If this email is registered, an OTP has been sent."}

    otp = generate_otp(payload.email.lower())
    logger.info(f"[OTP DEBUG] Code for {payload.email}: {otp}")

    try:
        send_otp_email(payload.email.lower(), otp)
        logger.info(f"OTP email sent successfully to {payload.email}")
    except Exception as exc:
        logger.error(f"Failed to send OTP email to {payload.email}: {exc}")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Could not send email: {str(exc)}",
        )

    return {"message": "OTP sent to your registered email."}


@router.post("/verify-otp", response_model=Token)
async def verify_otp_login(
    payload: OtpVerifyRequest,
    db: AsyncSession = Depends(get_db),
):
    """Verify OTP and return JWT access token."""
    email = payload.email.lower()

    if not verify_otp(email, payload.otp):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired OTP.",
        )

    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()

    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account not found or disabled.",
        )

    token = create_access_token(data={"sub": str(user.id), "role": user.role})
    return Token(
        access_token=token,
        token_type="bearer",
        user_id=user.id,
        name=user.name,
        role=user.role,
    )
