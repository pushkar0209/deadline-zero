from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.security import (
    create_access_token,
    generate_opaque_token,
    hash_opaque_token,
    hash_password,
    verify_password,
)
from app.db.session import get_db_session
from app.models.student import AcademicProfile, CareerPreference, StudentProfile
from app.models.user import AdminUser, PasswordResetToken, User, UserRole
from app.schemas.auth import (
    AuthTokenResponse,
    LoginRequest,
    MeResponse,
    PasswordResetConfirmBody,
    PasswordResetRequestBody,
    PasswordResetRequestResponse,
    RegisterRequest,
    UserSummary,
)
from app.services.audit import record_audit_log
from app.services.email_service import is_email_configured, send_email_notification
from app.services.organizations import create_organization_with_owner, list_user_memberships

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest, db: AsyncSession = Depends(get_db_session)):
    normalized_email = payload.email.strip().lower()
    existing = (
        await db.execute(select(User).where(User.email == normalized_email))
    ).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists",
        )

    is_configured_admin = normalized_email in {e.lower() for e in settings.admin_emails}
    user = User(
        email=normalized_email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role=UserRole.ADMIN.value if is_configured_admin else UserRole.STUDENT.value,
    )
    db.add(user)
    await db.flush()

    if is_configured_admin:
        db.add(AdminUser(user_id=user.id, admin_level="superadmin"))

    db.add(StudentProfile(user_id=user.id))
    db.add(AcademicProfile(user_id=user.id))
    db.add(CareerPreference(user_id=user.id))

    await record_audit_log(
        db,
        action="user.registered",
        actor_user_id=user.id,
        target_type="user",
        target_id=str(user.id),
        details={"email": user.email},
    )

    if payload.organization_name:
        org, _ = await create_organization_with_owner(
            db,
            name=payload.organization_name,
            owner_user_id=user.id,
        )
        await record_audit_log(
            db,
            action="organization.created",
            actor_user_id=user.id,
            organization_id=org.id,
            target_type="organization",
            target_id=str(org.id),
            details={"name": org.name},
        )

    await db.commit()
    await db.refresh(user)

    memberships = await list_user_memberships(db, user.id)
    token = create_access_token(user.id, user.email)
    return AuthTokenResponse(
        access_token=token,
        user=UserSummary.model_validate(user),
        memberships=memberships,
    )


@router.post("/login", response_model=AuthTokenResponse)
async def login(payload: LoginRequest, db: AsyncSession = Depends(get_db_session)):
    normalized_email = payload.email.strip().lower()
    user = (
        await db.execute(select(User).where(User.email == normalized_email))
    ).scalar_one_or_none()

    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is disabled",
        )

    if normalized_email in {e.lower() for e in settings.admin_emails} and user.role != UserRole.ADMIN.value:
        user.role = UserRole.ADMIN.value
        existing_admin = (
            await db.execute(select(AdminUser).where(AdminUser.user_id == user.id))
        ).scalar_one_or_none()
        if existing_admin is None:
            db.add(AdminUser(user_id=user.id, admin_level="superadmin"))

    await record_audit_log(
        db,
        action="user.logged_in",
        actor_user_id=user.id,
        target_type="user",
        target_id=str(user.id),
    )
    await db.commit()

    memberships = await list_user_memberships(db, user.id)
    token = create_access_token(user.id, user.email)
    return AuthTokenResponse(
        access_token=token,
        user=UserSummary.model_validate(user),
        memberships=memberships,
    )


@router.post("/logout")
async def logout(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
) -> dict[str, str]:
    await record_audit_log(
        db,
        action="user.logged_out",
        actor_user_id=current_user.id,
        target_type="user",
        target_id=str(current_user.id),
    )
    await db.commit()
    return {"message": "Signed out"}


@router.get("/me", response_model=MeResponse)
async def get_me(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    memberships = await list_user_memberships(db, current_user.id)
    return MeResponse(
        user=UserSummary.model_validate(current_user),
        memberships=memberships,
    )


@router.post("/password-reset/request", response_model=PasswordResetRequestResponse)
async def request_password_reset(
    payload: PasswordResetRequestBody,
    db: AsyncSession = Depends(get_db_session),
):
    normalized_email = payload.email.strip().lower()
    user = (
        await db.execute(select(User).where(User.email == normalized_email))
    ).scalar_one_or_none()

    raw_token: str | None = None
    if user is not None and user.is_active:
        raw_token, token_hash = generate_opaque_token()
        expires_at = datetime.now(UTC) + timedelta(minutes=settings.password_reset_expire_minutes)
        reset_entry = PasswordResetToken(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=expires_at,
        )
        db.add(reset_entry)
        await record_audit_log(
            db,
            action="user.password_reset_requested",
            actor_user_id=user.id,
            target_type="user",
            target_id=str(user.id),
        )
        await db.commit()
        if is_email_configured():
            await send_email_notification(
                to_email=user.email,
                subject="[DEADLINE ZERO] Password Reset Request",
                html_body=(
                    f"<p>Use this single-use reset token within {settings.password_reset_expire_minutes} minutes:</p>"
                    f"<pre>{raw_token}</pre>"
                ),
                text_body=f"Your DEADLINE ZERO password reset token: {raw_token}",
            )

    return PasswordResetRequestResponse(
        message="If an account exists for that email, a password reset token has been issued.",
        reset_token=raw_token if settings.environment in {"development", "test"} else None,
    )


@router.post("/password-reset/confirm")
async def confirm_password_reset(
    payload: PasswordResetConfirmBody,
    db: AsyncSession = Depends(get_db_session),
) -> dict[str, str]:
    token_hash = hash_opaque_token(payload.token)
    now = datetime.now(UTC)
    reset_entry = (
        await db.execute(select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash))
    ).scalar_one_or_none()

    if (
        reset_entry is None
        or reset_entry.used_at is not None
        or reset_entry.expires_at < now
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password reset token",
        )

    user = (
        await db.execute(select(User).where(User.id == reset_entry.user_id))
    ).scalar_one_or_none()
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User account unavailable",
        )

    user.password_hash = hash_password(payload.new_password)
    reset_entry.used_at = now
    await record_audit_log(
        db,
        action="user.password_reset_confirmed",
        actor_user_id=user.id,
        target_type="user",
        target_id=str(user.id),
    )
    await db.commit()
    return {"message": "Password updated successfully"}
