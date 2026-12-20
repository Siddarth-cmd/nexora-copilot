import { apiFetch } from './api';
import type { Stage } from './workspaceApi';

export type ChecklistItem = { id: string; label: string; required: boolean; done: boolean; system: boolean };
export type DocRef = { id: string; version: number; title?: string; approved?: boolean; digest?: string; report?: unknown; evidence?: unknown[] };
export type Followup = { id: string; kind: string; due: string; status: string; notes: string; draft?: string; sent_at?: string|null; execution?: {actual: string; reason?: string} };
export type CalendarEvent = { id: string; title: string; kind: string; start: string; timezone: string; all_day: boolean; duration: number; status: string; mode?: string; location?: string; meeting_url?: string|null; interviewer?: string; notes?: string; outcome?: string; application_id?: string; practice_session_id?: string; roadmap_id?: string; activity_id?: string; updated_at?: string };
export type Snapshot = { id: string; kind: string; created_at: string; payload: Record<string, unknown> };
export type ApplicationWorkspace = {
  id: string; stage: Stage; updated_at: string; approved: boolean; transitions: Stage[];
  workspace: {
    notes: string; employment: string; location: string; required_resume: boolean; required_letter: boolean;
    offer_deadline: string|null; archived: boolean; approval: string|null; submission: string|null;
    attachments: Record<string,DocRef>; interviews: Record<string,CalendarEvent>; followups: Record<string,Followup>;
  };
  opportunity: { id: string; source: string; job: Record<string,unknown>; revision: number }|null;
  readiness: { ready: boolean; blockers: string[]; recommendations: string[]; eligibility: string; compatibility: number|null; fingerprint: string;
    package: { documents: Record<string,DocRef>; checklist: ChecklistItem[]; match: unknown; requirements: unknown[] } };
  snapshots: Snapshot[];
};
export type AnalyticsRow = { id:string; company:string; role:string; stage:Stage; transitions:Stage[]; deadline:string|null; updated_at:string; archived:boolean; employment:string; location:string; approval:string|null; eligibility:string; compatibility:number|null; ready:boolean; submitted:boolean; followups:Followup[] };
export type Analytics = { applications: AnalyticsRow[]; counts:Record<string,number>; tracked:number; pending_followups:number; approved_packages:number; pending_reviews:number; recorded_submissions:number };
export type Notice = { key:string; title:string; status:string; application_id?:string };
export type LibraryDoc = { id:string; title:string; head:number; kind:'resume'|'letter'; job_id:string|null; archived:boolean };
const root = '/api/v1';
export const getApplicationWorkspace = (id:string, signal?:AbortSignal) => apiFetch<ApplicationWorkspace>(root+'/applications/'+id+'/workspace',{signal});
export const command = (view:ApplicationWorkspace, path:string, values:Record<string,unknown>, method='PUT') =>
  apiFetch<ApplicationWorkspace>(root+'/applications/'+view.id+'/'+path,{method,body:JSON.stringify({...values,expected_updated_at:view.updated_at})});
export const getAnalytics = (signal?:AbortSignal) => apiFetch<Analytics>(root+'/career/analytics',{signal});
export const getCalendar = (signal?:AbortSignal) => apiFetch<CalendarEvent[]>(root+'/career/calendar',{signal});
export const getNotifications = (signal?:AbortSignal) => apiFetch<Notice[]>(root+'/career/notifications',{signal});
export const changeNotice = (notice:Notice,status:string) => apiFetch(root+'/career/notifications/'+encodeURIComponent(notice.key)+'?status='+status,{method:'PUT'});
export const getLibrary = (signal?:AbortSignal) => apiFetch<LibraryDoc[]>(root+'/documents',{signal});
export const saveCalendar = (id:string,values:Record<string,unknown>) => apiFetch<CalendarEvent[]>(root+'/career/calendar/'+id,{method:'PUT',body:JSON.stringify(values)});
export async function downloadFile(path:string,filename:string) {
  const data=await apiFetch<Blob>(root+path);
  const url=URL.createObjectURL(data);
  const link=document.createElement('a');
  link.href=url; link.download=filename; link.click();
  setTimeout(()=>URL.revokeObjectURL(url),1000);
}

