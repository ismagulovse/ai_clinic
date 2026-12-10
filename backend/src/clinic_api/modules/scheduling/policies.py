"""Patient-owned policy storage and local booking eligibility."""

from dataclasses import dataclass
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from clinic_api.modules.scheduling.models import InsurancePolicy


class InvalidPolicy(Exception):
    def __init__(self, field: str):
        self.field = field


class PolicyNotUsable(Exception):
    pass


@dataclass(frozen=True)
class PolicyFormatEligibility:
    policy_id: int
    patient_id: int
    format_valid: Literal[True] = True
    insurer_confirmed: Literal[False] = False


def normalize_policy(
    policy_type: str, number: str, insurer: str
) -> tuple[str, str, str]:
    if policy_type not in {"oms", "dms"}:
        raise InvalidPolicy("policy_type")
    compact = "".join(char for char in number if not char.isspace())
    if (
        not compact
        or len(compact) > 64
        or any(char not in "0123456789" for char in compact)
    ):
        raise InvalidPolicy("policy_number")
    cleaned_insurer = insurer.strip()
    if not cleaned_insurer or len(cleaned_insurer) > 255:
        raise InvalidPolicy("insurer_name")
    return policy_type, compact, cleaned_insurer


def find_policy(
    db: Session, policy_type: str, number: str, insurer: str
) -> InsurancePolicy | None:
    return db.scalar(
        select(InsurancePolicy).where(
            InsurancePolicy.policy_type == policy_type,
            InsurancePolicy.policy_number == number,
            InsurancePolicy.insurer_name == insurer,
        )
    )


def check_policy_for_booking(
    db: Session, patient_id: int, policy_id: int
) -> PolicyFormatEligibility:
    policy = db.get(InsurancePolicy, policy_id)
    if policy is None or policy.patient_id != patient_id:
        raise PolicyNotUsable()
    try:
        normalize_policy(policy.policy_type, policy.policy_number, policy.insurer_name)
    except InvalidPolicy:
        raise PolicyNotUsable() from None
    return PolicyFormatEligibility(policy_id=policy_id, patient_id=patient_id)
