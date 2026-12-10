"""Atomic staff creation and safe administrative projection."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from clinic_api.modules.access.models import AdminProfile, Doctor, UserAccount
from clinic_api.modules.access.passwords import hash_password
from clinic_api.modules.access.staff_schemas import StaffInput, StaffView


def create_staff(db: Session, data: StaffInput) -> StaffView:
    account = UserAccount(
        login=data.login,
        password_hash=hash_password(data.initial_password),
        role=data.role,
        is_active=True,
        must_change_initial_password=True,
    )
    db.add(account)
    db.flush()
    if data.role == "doctor":
        db.add(
            Doctor(
                user_id=account.user_id,
                full_name=data.full_name,
                position=data.position,
                specialty=data.specialty,
            )
        )
    else:
        db.add(
            AdminProfile(
                user_id=account.user_id,
                full_name=data.full_name,
                position=data.position,
            )
        )
    db.flush()
    return StaffView(
        user_id=account.user_id,
        login=account.login,
        role=account.role,
        is_active=account.is_active,
        full_name=data.full_name,
        position=data.position,
        specialty=data.specialty if data.role == "doctor" else None,
    )


def list_staff(db: Session) -> list[StaffView]:
    accounts = db.scalars(
        select(UserAccount).where(UserAccount.role.in_(("doctor", "admin")))
    )
    result = []
    for account in accounts:
        model = Doctor if account.role == "doctor" else AdminProfile
        profile = db.scalar(select(model).where(model.user_id == account.user_id))
        if profile is not None:
            result.append(
                StaffView(
                    user_id=account.user_id,
                    login=account.login,
                    role=account.role,
                    is_active=account.is_active,
                    full_name=profile.full_name,
                    position=profile.position,
                    specialty=(
                        profile.specialty if account.role == "doctor" else None
                    ),
                )
            )
    return result
