import { useEffect, useRef, useState, type FormEvent } from 'react';
import { session } from '../auth/api';
import { navigate } from '../auth/navigation';

type Patient = { patient_id: number; patient_number: string; full_name: string; birth_date: string };
type Diagnosis = { diagnosis_id: number; diagnosis_code: string; diagnosis_text: string };
type Prescription = { prescription_id: number; medication_name: string; dosage: string; frequency: string; duration: string; instructions: string };
type Result = { result_id: number; analyte_code: string; result_value: string; result_unit: string; collected_on: string };
type Document = { document_id: number; kind: string; document_number: string; issued_at: string };
type Visit = { visit_id: number; actual_started_at: string; archived_at: string | null; clinical_notes: string | null;
  diagnoses: Diagnosis[]; prescriptions: Prescription[]; results: Result[]; documents: Document[] };
type Card = Patient & { visits: Visit[] };

export function AdminCardPage() {
  const [allowed, setAllowed] = useState(false);
  const [query, setQuery] = useState('');
  const [patients, setPatients] = useState<Patient[]>([]);
  const [card, setCard] = useState<Card | null>(null);
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);
  const request = useRef<AbortController | null>(null);

  useEffect(() => {
    let active = true;
    void session().then((result) => {
      if (!active) return;
      if (result.kind === 'unauthorized') { navigate('/login'); return; }
      if (result.kind === 'ok' && result.value.must_change_initial_password) { navigate('/change-password'); return; }
      if (result.kind === 'ok' && result.value.role === 'admin') setAllowed(true);
      else setMessage('Доступ запрещён.');
    });
    return () => { active = false; request.current?.abort(); };
  }, []);

  async function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    request.current?.abort();
    setCard(null); setPatients([]); setMessage('');
    if (!query.trim()) { setMessage('Введите номер или ФИО.'); return; }
    const controller = new AbortController(); request.current = controller; setBusy(true);
    try {
      const response = await fetch(`/api/medical-records/admin/patients?q=${encodeURIComponent(query.trim())}`,
        { credentials: 'same-origin', cache: 'no-store', signal: controller.signal });
      if (controller.signal.aborted) return;
      if (!response.ok) { setMessage('Не удалось найти пациентов.'); return; }
      const found = await response.json() as Patient[];
      if (controller.signal.aborted) return;
      setPatients(found); if (found.length === 0) setMessage('Пациенты не найдены.');
    } catch { if (!controller.signal.aborted) setMessage('Не удалось найти пациентов.'); }
    finally { if (!controller.signal.aborted) setBusy(false); }
  }

  async function selectPatient(patient: Patient) {
    request.current?.abort(); setCard(null); setMessage('');
    const controller = new AbortController(); request.current = controller; setBusy(true);
    try {
      const response = await fetch(`/api/medical-records/admin/patients/${patient.patient_id}`,
        { credentials: 'same-origin', cache: 'no-store', signal: controller.signal });
      if (controller.signal.aborted) return;
      if (!response.ok) { setMessage('Не удалось открыть карту.'); return; }
      const data = await response.json() as Card;
      if (!controller.signal.aborted) setCard(data);
    } catch { if (!controller.signal.aborted) setMessage('Не удалось открыть карту.'); }
    finally { if (!controller.signal.aborted) setBusy(false); }
  }

  return <main className="page"><section className="card" aria-labelledby="page-title">
    <p className="eyebrow">АС «Клиника»</p><h1 id="page-title">Медицинские карты</h1>
    <p className="intro">Просмотр истории пациента администратором</p>
    {allowed && <>
      <form onSubmit={(event) => { void search(event); }}>
        <label htmlFor="patient-query">Номер или ФИО пациента</label>
        <input id="patient-query" value={query} onChange={(event) => setQuery(event.target.value)} />
        <button type="submit" disabled={busy}>Найти</button>
      </form>
      {patients.length > 0 && <section aria-label="Найденные пациенты"><h2>Пациенты</h2><ul>
        {patients.map((patient) => <li key={patient.patient_id}><button type="button" onClick={() => { void selectPatient(patient); }}>
          {patient.full_name} · № {patient.patient_number} · {patient.birth_date}
        </button></li>)}
      </ul></section>}
      {card && <section aria-label="Карта пациента"><h2>{card.full_name} · № {card.patient_number}</h2>
        <p>Дата рождения: {card.birth_date}</p>
        {card.visits.length === 0 ? <p>Визитов нет.</p> : card.visits.map((visit) => <article key={visit.visit_id}>
          <h3>Визит {visit.actual_started_at}{visit.archived_at ? ' · Архив' : ''}</h3>
          {visit.clinical_notes && <p>{visit.clinical_notes}</p>}
          <h4>Диагнозы</h4><ul>{visit.diagnoses.map((item) => <li key={item.diagnosis_id}>{item.diagnosis_code}: {item.diagnosis_text}</li>)}</ul>
          <h4>Назначения</h4><ul>{visit.prescriptions.map((item) => <li key={item.prescription_id}>{item.medication_name}: {item.dosage}, {item.frequency}, {item.duration}. {item.instructions}</li>)}</ul>
          <h4>Анализы</h4><ul>{visit.results.map((item) => <li key={item.result_id}>{item.collected_on}: {item.analyte_code} — {item.result_value} {item.result_unit}</li>)}</ul>
          <h4>Готовые документы</h4><ul>{visit.documents.map((item) => <li key={item.document_id}>{item.kind} № {item.document_number} ({item.issued_at})</li>)}</ul>
        </article>)}
      </section>}
    </>}
    {busy && <p role="status">Загрузка…</p>}
    {message && <p role="alert">{message}</p>}
    <a className="page-link" href="/account">К аккаунту</a>
  </section></main>;
}
