"""Read-only administrative medical history queries."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from clinic_api.modules.access.models import Patient
from clinic_api.modules.medical_records.models import (
    LabResult,
    MedicalDocument,
    Prescription,
    Visit,
    VisitDiagnosis,
    VisitService,
)
from clinic_api.modules.scheduling.models import Appointment


def search_patients(db: Session, query: str) -> list[dict]:
    term = query.strip()
    if not term:
        return []
    escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    rows = db.scalars(
        select(Patient)
        .where(
            (Patient.patient_number == term)
            | Patient.full_name.ilike(f"%{escaped}%", escape="\\")
        )
        .order_by(Patient.full_name, Patient.patient_number, Patient.patient_id)
        .limit(50)
    )
    return [
        dict(
            patient_id=p.patient_id,
            patient_number=p.patient_number,
            full_name=p.full_name,
            birth_date=p.birth_date,
        )
        for p in rows
    ]


def patient_history(db: Session, patient: Patient) -> dict:
    visits = db.scalars(
        select(Visit)
        .join(Appointment, Visit.appointment_id == Appointment.appointment_id)
        .where(Appointment.patient_id == patient.patient_id)
        .order_by(Visit.actual_started_at.desc(), Visit.visit_id.desc())
    ).all()
    history = []
    for visit in visits:
        diagnoses = db.scalars(
            select(VisitDiagnosis)
            .where(VisitDiagnosis.visit_id == visit.visit_id)
            .order_by(VisitDiagnosis.diagnosis_id)
        ).all()
        prescriptions = db.scalars(
            select(Prescription)
            .where(Prescription.visit_id == visit.visit_id)
            .order_by(Prescription.prescription_id)
        ).all()
        results = db.scalars(
            select(LabResult)
            .join(VisitService)
            .where(VisitService.visit_id == visit.visit_id)
            .order_by(LabResult.result_id)
        ).all()
        documents = db.scalars(
            select(MedicalDocument)
            .where(
                MedicalDocument.visit_id == visit.visit_id,
                MedicalDocument.status.collate("utf8mb4_bin") == "issued",
            )
            .order_by(MedicalDocument.document_id)
        ).all()
        history.append(
            dict(
                visit_id=visit.visit_id,
                appointment_id=visit.appointment_id,
                actual_started_at=visit.actual_started_at,
                actual_ended_at=visit.actual_ended_at,
                archived_at=visit.archived_at,
                clinical_notes=visit.clinical_notes,
                diagnoses=[
                    dict(
                        diagnosis_id=d.diagnosis_id,
                        diagnosis_code=d.diagnosis_code,
                        diagnosis_text=d.diagnosis_text,
                        is_primary=d.is_primary,
                    )
                    for d in diagnoses
                ],
                prescriptions=[
                    dict(
                        prescription_id=p.prescription_id,
                        medication_name=p.medication_name,
                        dosage=p.dosage,
                        frequency=p.frequency,
                        duration=p.duration,
                        instructions=p.instructions,
                    )
                    for p in prescriptions
                ],
                results=[
                    dict(
                        result_id=r.result_id,
                        analyte_code=r.analyte_code,
                        result_value=r.result_value,
                        result_unit=r.result_unit,
                        collected_on=r.collected_on,
                        recorded_at=r.recorded_at,
                    )
                    for r in results
                ],
                documents=[
                    dict(
                        document_id=d.document_id,
                        kind=d.kind,
                        document_number=d.document_number,
                        issued_at=d.issued_at,
                    )
                    for d in documents
                ],
            )
        )
    return dict(
        patient_id=patient.patient_id,
        patient_number=patient.patient_number,
        full_name=patient.full_name,
        birth_date=patient.birth_date,
        visits=history,
    )
