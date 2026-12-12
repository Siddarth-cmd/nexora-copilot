import type { ReactNode } from 'react';
import { Button } from '../../components/common/UIComponents';

export const inputClass =
  'mt-1 block w-full rounded-md border border-charcoal-200 bg-white px-3 py-2 text-sm text-charcoal-900 focus:border-steel-600 focus:outline-none focus:ring-1 focus:ring-steel-600';

export function RequestError({ message, retry }: { message: string; retry?: () => void }) {
  return (
    <div role="alert" className="rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-800">
      <p>{message}</p>
      {retry && <Button size="sm" variant="outline" className="mt-2" onClick={retry}>Retry</Button>}
    </div>
  );
}

export function Field({ label, children }: { label: string; children: ReactNode }) {
  return <label className="block text-sm font-medium text-charcoal-800">{label}{children}</label>;
}
