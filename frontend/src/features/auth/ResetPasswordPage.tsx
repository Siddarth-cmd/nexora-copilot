import { useState, type FormEvent } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '../../auth/AuthContext';
import { Button, Panel, PanelBody, PanelHeader } from '../../components/common/UIComponents';
import { supabase } from '../../lib/supabaseClient';
import { Field, inputClass, RequestError } from '../workspace/WorkspaceUI';

export function ResetPasswordPage() {
  const { loading, user } = useAuth();
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const navigate = useNavigate();

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const password = String(data.get('password'));
    if (password !== data.get('confirm')) {
      setError('The passwords must match.');
      return;
    }
    setSaving(true);
    setError('');
    try {
      const result = await supabase.auth.updateUser({ password });
      if (result.error) setError(result.error.message);
      else navigate('/app/dashboard', { replace: true });
    } catch {
      setError('Could not update your password. Try again.');
    } finally {
      setSaving(false);
    }
  }

  return (
    <main className="grid min-h-screen place-items-center bg-canvas-100 p-5">
      <Panel className="w-full max-w-md">
        <PanelHeader title="Set a new password" />
        <PanelBody>
          {loading && <p role="status">Checking recovery session…</p>}
          {!loading && !user && (
            <Link className="text-sm font-semibold text-steel-700 underline" to="/forgot-password">Request a new recovery link</Link>
          )}
          {!loading && user && (
            <form onSubmit={submit} className="space-y-4">
              <Field label="New password">
                <input type="password" name="password" autoComplete="new-password" minLength={6} required className={inputClass} />
              </Field>
              <Field label="Confirm password">
                <input type="password" name="confirm" autoComplete="new-password" minLength={6} required className={inputClass} />
              </Field>
              {error && <RequestError message={error} />}
              <Button type="submit" disabled={saving}>{saving ? 'Saving…' : 'Save password'}</Button>
            </form>
          )}
        </PanelBody>
      </Panel>
    </main>
  );
}
