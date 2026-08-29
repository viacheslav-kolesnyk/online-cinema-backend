from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy import delete, and_

from app.database import get_db
from app.config import settings
from app.auth.models import User, UserGroup, UserGroupEnum, ActivationToken, PasswordResetToken, RefreshToken
from app.auth.schemas import (
    UserRegisterSchema, UserLoginSchema, TokenResponseSchema, RefreshTokenRequestSchema,
    PasswordChangeSchema, RequestEmailSchema, ResetPasswordSubmitSchema, GroupAssignmentSchema
)
from app.auth.utils import hash_password, verify_password, generate_secure_token, create_jwt_token
from app.auth.dependencies import get_current_user, get_admin_guard
from app.tasks.worker import send_transactional_email_task

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication & Access Controls"])


# Simple console email sender mock helper
def log_activation_email(email: str, token: str):
    print(f"\n[EMAIL DISPATCH] To: {email} | Link: http://cinema.local{token}\n")


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(payload: UserRegisterSchema, db: AsyncSession = Depends(get_db)):
    # 1. Unique email check
    existing_user = await db.execute(select(User).where(User.email == payload.email))
    if existing_user.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Email already registered.")

    # 2. Fetch or initialize default user group
    group_res = await db.execute(select(UserGroup).where(UserGroup.name == UserGroupEnum.USER))
    group = group_res.scalar_one_or_none()
    if not group:
        group = UserGroup(name=UserGroupEnum.USER)
        db.add(group)
        await db.flush()

    # 3. Create unactivated user record
    new_user = User(
        email=payload.email,
        hashed_password=hash_password(payload.password),
        group_id=group.id,
        is_active=False
    )
    db.add(new_user)
    await db.flush()

    # 4. Issue Activation Token
    token_str = generate_secure_token()
    act_token = ActivationToken(
        user_id=new_user.id,
        token=token_str,
        expires_at=datetime.now(timezone.utc) + timedelta(hours=24)
    )
    db.add(act_token)

    # Offload transmission workload to background worker threads
    send_transactional_email_task.delay(
        recipient_email=new_user.email,
        subject="Activate Your Online Cinema Account",
        message_body=f"Click the link to activate your account within 24 hours: http://cinema.local{token_str}"
    )
    return {"message": "Registration successful. Please check your email to activate your account."}


@router.post("/activate")
async def activate_account(token: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(ActivationToken).where(ActivationToken.token == token))
    token_record = result.scalar_one_or_none()

    if not token_record or token_record.expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="Activation token is missing or has expired.")

    user_res = await db.execute(select(User).where(User.id == token_record.user_id))
    user = user_res.scalar_one_or_none()

    user.is_active = True
    await db.delete(token_record)
    return {"message": "Account successfully activated. You can now login."}


@router.post("/resend-activation")
async def resend_activation(payload: RequestEmailSchema, db: AsyncSession = Depends(get_db)):
    user_res = await db.execute(select(User).where(User.email == payload.email))
    user = user_res.scalar_one_or_none()

    if not user:
        return {"message": "If the account exists, a new link has been dispatched."}
    if user.is_active:
        raise HTTPException(status_code=400, detail="Account is already active.")

    # Delete previous token if any
    await db.execute(delete(ActivationToken).where(ActivationToken.user_id == user.id))

    token_str = generate_secure_token()
    new_token = ActivationToken(
        user_id=user.id,
        token=token_str,
        expires_at=datetime.now(timezone.utc) + timedelta(hours=24)
    )
    db.add(new_token)

    send_transactional_email_task.delay(
        recipient_email=user.email,
        subject="New Account Activation Request",
        message_body=f"Your replacement link is valid for another 24 hours: http://cinema.local{token_str}"
    )
    return {"message": "If the account exists, a new link has been dispatched."}


@router.post("/login", response_model=TokenResponseSchema)
async def login(payload: UserLoginSchema, db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(User).where(User.email == payload.email))
    user = res.scalar_one_or_none()

    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Please activate your account before logging in.")

    access_token = create_jwt_token({"sub": str(user.id)}, timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))
    refresh_token_str = generate_secure_token()

    db_refresh = RefreshToken(
        user_id=user.id,
        token=refresh_token_str,
        expires_at=datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    )
    db.add(db_refresh)

    return {"access_token": access_token, "refresh_token": refresh_token_str}


@router.post("/logout")
async def logout(payload: RefreshTokenRequestSchema, db: AsyncSession = Depends(get_db),
                 current_user: User = Depends(get_current_user)):
    await db.execute(delete(RefreshToken).where(RefreshToken.token == payload.refresh_token))
    return {"message": "Logged out successfully. Token context revoked."}


@router.post("/refresh", response_model=TokenResponseSchema)
async def refresh_tokens(payload: RefreshTokenRequestSchema, db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(RefreshToken).where(RefreshToken.token == payload.refresh_token))
    db_token = res.scalar_one_or_none()

    if not db_token or db_token.expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=401, detail="Invalid or expired refresh token.")

    access_token = create_jwt_token({"sub": str(db_token.user_id)},
                                    timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))
    new_refresh_str = generate_secure_token()

    # Cycle the refresh token
    await db.delete(db_token)
    new_db_token = RefreshToken(
        user_id=db_token.user_id,
        token=new_refresh_str,
        expires_at=datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    )
    db.add(new_db_token)

    return {"access_token": access_token, "refresh_token": new_refresh_str}


@router.post("/change-password")
async def change_password(payload: PasswordChangeSchema, db: AsyncSession = Depends(get_db),
                          current_user: User = Depends(get_current_user)):
    if not verify_password(payload.old_password, current_user.hashed_password):
        raise HTTPException(status_code=400, detail="Incorrect old password entry.")
    current_user.hashed_password = hash_password(payload.new_password)
    return {"message": "Password changed successfully."}


# --- FORGOT / RESET PASSWORD MANAGEMENT PIPELINES ---

@router.post("/forgot-password")
async def forgot_password(payload: RequestEmailSchema, db: AsyncSession = Depends(get_db)):
    """Generates an evaluation reset token if the target email is registered and actively verified."""
    user_res = await db.execute(select(User).where(and_(User.email == payload.email, User.is_active)))

    user = user_res.scalar_one_or_none()

    # Defensive design mask: response matches to protect registration metrics from sniffing attempts
    if not user:
        return {"message": "If the account exists and is verified, a password reset link has been dispatched."}

    # Remove existing obsolete reset attempts
    await db.execute(delete(PasswordResetToken).where(PasswordResetToken.user_id == user.id))

    reset_token_str = generate_secure_token()
    new_reset_token = PasswordResetToken(
        user_id=user.id,
        token=reset_token_str,
        expires_at=datetime.now(timezone.utc) + timedelta(hours=2)  # 2-hour window
    )
    db.add(new_reset_token)

    send_transactional_email_task.delay(
        recipient_email=user.email,
        subject="Reset Your Online Cinema Password",
        message_body=f"Reset your credentials without confirming your old password: "
                     f"http://cinema.local{reset_token_str}"
    )
    return {"message": "If the account exists and is verified, a password reset link has been dispatched."}


@router.post("/reset-password-submit")
async def reset_password_submit(payload: ResetPasswordSubmitSchema, db: AsyncSession = Depends(get_db)):
    """Verifies token validity periods and rewrites passwords without asking for historical context keys."""
    token_res = await db.execute(select(PasswordResetToken).where(PasswordResetToken.token == payload.token))
    token_record = token_res.scalar_one_or_none()

    if not token_record or token_record.expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="Password reset token is missing or has expired.")

    user_res = await db.execute(select(User).where(User.id == token_record.user_id))
    user = user_res.scalar_one_or_none()

    user.hashed_password = hash_password(payload.new_password)
    await db.delete(token_record)

    # Invalidate old sessions for safety
    await db.execute(delete(RefreshToken).where(RefreshToken.user_id == user.id))

# --- ADMINISTRATIVE OVERRIDE OPERATIONS ---


@router.put("/admin/change-group", dependencies=[Depends(get_admin_guard)])
async def admin_change_user_group(payload: GroupAssignmentSchema, db: AsyncSession = Depends(get_db)):
    user_res = await db.execute(select(User).where(User.id == payload.user_id))
    user = user_res.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User target profile not found.")

    grp_res = await db.execute(select(UserGroup).where(UserGroup.name == payload.group_name))
    group = grp_res.scalar_one_or_none()
    if not group:
        raise HTTPException(status_code=400, detail="Target group does not exist.")

    user.group_id = group.id
    return {"message": f"User group successfully updated to {payload.group_name}."}


@router.post("/admin/activate/{user_id}", dependencies=[Depends(get_admin_guard)])
async def admin_manually_activate_user(user_id: int, db: AsyncSession = Depends(get_db)):
    user_res = await db.execute(select(User).where(User.id == user_id))
    user = user_res.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User target profile not found.")

    user.is_active = True
    await db.execute(delete(ActivationToken).where(ActivationToken.user_id == user_id))
    return {"message": "User account activated manually by administration overrides."}
