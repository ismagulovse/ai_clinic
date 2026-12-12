"""Staff role/profile changes in one database transaction."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from clinic_api.modules.access.models import AdminProfile, Doctor, UserAccount
from clinic_api.modules.access.staff_schemas import (
    StaffSettingsInput,
    StaffSettingsView,
)
from clinic_api.modules.scheduling.doctor_services import (
    list_doctor_services,
    replace_doctor_services,
)
from clinic_api.modules.scheduling.models import Appointment, ScheduleSlot


class StaffChangeConflict(Exception):
    def __init__(self, code: str):
        self.code = code


def _view(db: Session, account: UserAccount) -> StaffSettingsView:
    doctor = db.scalar(select(Doctor).where(Doctor.user_id == account.user_id))
    admin = db.scalar(
        select(AdminProfile).where(AdminProfile.user_id == account.user_id)
    )
    profile = doctor if account.role == "doctor" else admin
    if profile is None:
        raise StaffChangeConflict("profile_missing")
    return StaffSettingsView(
        user_id=account.user_id,
        login=account.login,
        role=account.role,
        is_active=account.is_active,
        full_name=profile.full_name,
        position=profile.position,
        specialty=doctor.specialty if account.role == "doctor" else None,
        service_codes=list_doctor_services(db, doctor.doctor_id)
        if account.role == "doctor"
        else [],
    )


def get_staff_settings(db: Session, user_id: int) -> StaffSettingsView | None:
    account = db.get(UserAccount, user_id)
    if account is None or account.role not in {"doctor", "admin"}:
        return None
    return _view(db, account)


def change_staff_settings(
    db: Session, user_id: int, data: StaffSettingsInput
) -> StaffSettingsView | None:
    # Every admin demotion takes the same ordered lock set before its target row.
    # Locking the target first lets two last-admin demotions deadlock each other.
    active_admins: list[int] | None = None
    if data.role == "doctor":
        active_admins = list(
            db.scalars(
                select(UserAccount.user_id)
                .where(UserAccount.role == "admin", UserAccount.is_active.is_(True))
                .order_by(UserAccount.user_id)
                .with_for_update()
            )
        )
    account = db.scalar(
        select(UserAccount).where(UserAccount.user_id == user_id).with_for_update()
    )
    if account is None or account.role not in {"doctor", "admin"}:
        return None
    doctor = db.scalar(
        select(Doctor).where(Doctor.user_id == user_id).with_for_update()
    )
    admin = db.scalar(
        select(AdminProfile).where(AdminProfile.user_id == user_id).with_for_update()
    )
    if account.role == "doctor" and data.role == "admin" and doctor is not None:
        # Lock the parent slots before checking appointments. InnoDB's FK check
        # then blocks a concurrent insert into these slots until commit.
        slot_ids = list(
            db.scalars(
                select(ScheduleSlot.slot_id)
                .where(ScheduleSlot.doctor_id == doctor.doctor_id)
                .order_by(ScheduleSlot.slot_id)
                .with_for_update()
            )
        )
        active = db.scalar(
            select(Appointment.appointment_id)
            .where(
                Appointment.slot_id.in_(slot_ids),
                Appointment.status.in_(("booked", "confirmed")),
            )
            .limit(1)
            .with_for_update()
        )
        if active is not None:
            raise StaffChangeConflict("active_appointments")
    if account.role == "admin" and data.role == "doctor":
        if account.is_active and active_admins is not None and len(active_admins) <= 1:
            raise StaffChangeConflict("last_admin")
    if data.role == "doctor":
        if doctor is None:
            doctor = Doctor(
                user_id=user_id,
                full_name=data.full_name,
                position=data.position,
                specialty=data.specialty,
            )
            db.add(doctor)
            db.flush()
        else:
            doctor.full_name = data.full_name
            doctor.position = data.position
            doctor.specialty = data.specialty
        replace_doctor_services(db, doctor.doctor_id, data.service_codes)
    else:
        if admin is None:
            db.add(
                AdminProfile(
                    user_id=user_id, full_name=data.full_name, position=data.position
                )
            )
        else:
            admin.full_name = data.full_name
            admin.position = data.position
    account.role = data.role
    db.flush()
    return _view(db, account)
