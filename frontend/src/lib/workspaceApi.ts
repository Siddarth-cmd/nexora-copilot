import { apiFetch, type Profile } from './api';

const root = '/api/v1';
const body = (method: string, data: unknown): RequestInit => ({
  method,
  body: JSON.stringify(data),
});

export const saveProfile = (profile: Pick<Profile,
  'full_name' | 'branch' | 'batch_year' | 'cgpa' | 'backlogs' | 'eligible_locations'
>) => apiFetch<Profile>(root + '/profile/me', body('PATCH', profile));

export type Consent = { consent_type: string; granted: boolean };
export type Resume = { id: string; filename: string; size_bytes: number; created_at: string };
export type ResumeTask = {
  id: string;
  status: 'queued' | 'running' | 'succeeded' | 'failed';
  resource: { id: string };
  error: { message: string } | null;
};
export type Fact = {
  id: string;
  type: string;
  data: Record<string, unknown>;
  status: 'pending_confirmation' | 'confirmed' | 'archived';
  source_ref: { resume_id?: string; excerpt?: string } | null;
};

export const listConsents = (signal: AbortSignal) =>
  apiFetch<Consent[]>(root + '/profile/me/consents', { signal });
export const setResumeConsent = (granted: boolean) =>
  apiFetch<Consent>(root + '/profile/me/consents/resume_processing', body('PUT', { granted }));
export const listResumes = (signal: AbortSignal) => apiFetch<Resume[]>(root + '/resumes', { signal });
export const listResumeTasks = (signal: AbortSignal) =>
  apiFetch<ResumeTask[]>(root + '/tasks?kind=resume_parse', { signal });
export const listFacts = (signal: AbortSignal) =>
  apiFetch<Fact[]>(root + '/profile/facts', { signal });
export const uploadResume = (file: File, signal: AbortSignal) => {
  const payload = new FormData();
  payload.set('file', file);
  return apiFetch<{ resume: Resume; task: ResumeTask }>(
    root + '/resumes', { method: 'POST', body: payload, signal },
  );
};
export const confirmFact = (id: string) =>
  apiFetch<{ confirmed: string[] }>(root + '/profile/facts/confirm', body('POST', { fact_ids: [id] }));
export const archiveFact = (id: string) =>
  apiFetch<Fact>(root + '/profile/facts/' + id + '/archive', { method: 'POST' });
export const editFact = (id: string, data: Fact['data']) =>
  apiFetch<Fact>(root + '/profile/facts/' + id, body('PATCH', { data }));

export const applicationStages = [
  'Interested', 'Preparing', 'Applied', 'Assessment', 'Interview', 'Offer', 'Rejected', 'Withdrawn',
] as const;
export type Stage = typeof applicationStages[number];
export type ApplicationInput = {
  company: string;
  role: string;
  deadline: string | null;
  posting_url: string | null;
  stage: Stage;
  note: string | null;
};
export type TrackedApplication = Omit<ApplicationInput, 'note'> & { id: string; updated_at: string };
export type ApplicationDetail = TrackedApplication & {
  history: { id: number; stage: Stage; note: string | null; created_at: string }[];
};

const applications = root + '/applications';
export const listApplications = (signal: AbortSignal) =>
  apiFetch<TrackedApplication[]>(applications, { signal });
export const createApplication = (application: ApplicationInput) =>
  apiFetch<TrackedApplication>(applications, body('POST', application));
export const getApplication = (id: string, signal: AbortSignal) =>
  apiFetch<ApplicationDetail>(applications + '/' + id, { signal });
export const updateApplication = (id: string, application: ApplicationInput, updatedAt: string) =>
  apiFetch<ApplicationDetail>(applications + '/' + id, body('PATCH', {
    ...application, expected_updated_at: updatedAt,
  }));
