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
export type Resume = { active:boolean; archived_at:string|null; report:{mode?:string;warnings?:string[];qualification_observations?:{kind:string;location:string;excerpt:string}[];items?:{id:string;type:string;label:string;relation:string}[]}; id: string; filename: string; size_bytes: number; created_at: string };
export type ResumeTask = {
  id: string;
  status: 'queued' | 'running' | 'succeeded' | 'failed';
  resource: { id: string };
  error: { message: string } | null;
};
export type Fact = {
  source: 'student' | 'resume';
  revision: number;
  created_at: string;
  updated_at: string;
  id: string;
  type: string;
  data: Record<string, unknown>;
  status: 'pending_confirmation' | 'confirmed' | 'archived';
  confidence?:string;
  decisions?:{action:string;revision:number;at:string}[];
  source_ref: { filename?:string; page?:number; section?:string; locations?:string[]; method?:string; extracted_at?:string; relation?:string; existing?:Record<string,unknown>; target_id?:string; resume_id?: string; excerpt?: string } | null;
};

export const listConsents = (signal: AbortSignal) =>
  apiFetch<Consent[]>(root + '/profile/me/consents', { signal });
export const setResumeConsent = (granted: boolean) =>
  apiFetch<Consent>(root + '/profile/me/consents/resume_processing', body('PUT', { granted }));
export const listResumes = (signal: AbortSignal) => apiFetch<Resume[]>(root + '/resumes', { signal });
export const listResumeTasks = (signal: AbortSignal) =>
  apiFetch<ResumeTask[]>(root + '/tasks?kind=resume_parse', { signal });
export const listFacts = (signal: AbortSignal, archived=false) =>
  apiFetch<Fact[]>(root + '/profile/facts'+(archived?'?status=archived':''), { signal });
export const uploadResume = (file: File, signal: AbortSignal, assist=false) => {
  const payload = new FormData();
  payload.set('file', file);
  return apiFetch<{ duplicate:boolean; resume: Resume; task: ResumeTask }>(
    root + '/resumes?assist='+assist, { method: 'POST', body: payload, signal },
  );
};
export const confirmFact = (id: string, revision: number) =>
  apiFetch<{ confirmed: string[] }>(root + '/profile/facts/confirm', body('POST', { fact_ids: [id], expected_revisions: { [id]: revision } }));
export const archiveFact = (id: string, revision: number) =>
  apiFetch<Fact>(root + '/profile/facts/' + id + '/archive?expected_revision=' + revision, { method: 'POST' });
export const editFact = (id: string, data: Fact['data'], revision: number) =>
  apiFetch<Fact>(root + '/profile/facts/' + id, body('PATCH', { data, expected_revision: revision }));

export const applicationStages = [
  'Interested', 'Preparing', 'Applied', 'Assessment', 'Interview', 'Offer', 'Rejected', 'Withdrawn', 'Ready for review', 'Approved', 'Offer accepted', 'Offer declined', 'Closed',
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
  allowed_stages: Stage[];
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

export type Workspace = {
  profile: Profile & {
    grading_scale: string; onboarding_step: number; updated_at: string;
    details: Record<string, unknown>; preferences: Record<string, unknown>;
  };
  facts: Fact[];
  counts: Record<string, number>;
  completeness: { percentage: number; recommendations: string[]; completed: string[]; explanation: string };
};
export const loadWorkspace = (signal: AbortSignal) =>
  apiFetch<Workspace>(root + '/profile/me/workspace', { signal });
export const patchProfile = (values: Record<string, unknown>, stamp: string) =>
  apiFetch<Workspace['profile']>(root + '/profile/me', body('PATCH', { ...values, expected_updated_at: stamp }));
export const addFact = (type: string, data: Fact['data']) =>
  apiFetch<Fact>(root + '/profile/facts', body('POST', { type, data }));

export const versionAction=(id:string,action:string)=>apiFetch(root+'/resumes/'+id+(action==='delete'?'':'/'+action),{method:action==='delete'?'DELETE':'POST'});
export const resolveFact=(fact:Fact,action:string)=>apiFetch(root+'/profile/facts/'+fact.id+'/resolve',body('POST',{action,expected_revision:fact.revision}));
export const confirmGroup=(facts:Fact[])=>apiFetch(root+'/profile/facts/confirm',body('POST',{fact_ids:facts.map(f=>f.id),expected_revisions:Object.fromEntries(facts.map(f=>[f.id,f.revision]))}));
export const historyFor=(id:string)=>apiFetch<{revision:number;created_at:string;data:Fact['data']}[]>(root+'/profile/facts/'+id+'/revisions');

export const moveApplication=(id:string,stage:Stage,expected_updated_at:string)=>apiFetch<ApplicationDetail>(applications+'/'+id,body('PATCH',{stage,expected_updated_at}));
