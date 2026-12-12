import { ApiError } from '../../lib/api';

export function messageFor(error: unknown): string {
  if (error instanceof ApiError) {
    const first = error.details[0];
    if (error.status === 422 && first && typeof first === 'object' && 'msg' in first) {
      return String(first.msg);
    }
    return error.message;
  }
  return 'Could not reach Nexora. Check your connection and try again.';
}

export const formText = (form: FormData, key: string) => String(form.get(key) ?? '').trim();

export function formatDeadline(value: string) {
  return new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeZone: 'UTC' })
    .format(new Date(value));
}
