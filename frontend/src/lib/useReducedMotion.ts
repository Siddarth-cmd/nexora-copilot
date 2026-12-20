import {useSyncExternalStore} from 'react';

const query = typeof window === 'undefined' || !window.matchMedia
  ? null
  : window.matchMedia('(prefers-reduced-motion: reduce)');

function subscribe(notify: () => void) {
  query?.addEventListener('change', notify);
  return () => query?.removeEventListener('change', notify);
}

const getPreference = () => query?.matches ?? true;

// Keep mounted animations in sync with settings changes without a page reload.
export function useReducedMotion() {
  return useSyncExternalStore(subscribe, getPreference, () => true);
}
