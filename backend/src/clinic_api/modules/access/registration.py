"""Atomic registration writes. The caller owns the transaction boundary."""

from sqlalchemy.orm import Session

from clinic_api.modules.access.models import Patient, UserAccount
from clinic_api.modules.access.passwords import hash_password
from clinic_api.modules.access.schemas import RegistrationInput


def register_patient(session: Session, data: RegistrationInput) -> str:
    account = UserAccount(
        login=data.login,
        password_hash=hash_password(data.password),
        role="patient",
    )
    session.add(account)
    session.flush()
    patient_number = str(account.user_id).zfill(6)
    session.add(
        Patient(
            user_id=account.user_id,
            patient_number=patient_number,
            full_name=data.full_name,
            birth_date=data.birth_date,
            phone=data.phone,
            email=data.email,
        )
    )
    session.flush()
    return patient_number
