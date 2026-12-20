import { apiFetch } from './api';

export type StudentSettings = {
  provider: string;
  timezone: string;
  interview_difficulty: string;
  interview_feedback: string;
  show_notifications: boolean;
};

export const loadStudentSettings = (signal: AbortSignal) =>
  apiFetch<StudentSettings>('/api/v1/ai/preferences', { signal });
