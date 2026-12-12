import { useState, type FormEvent } from 'react';
import { useNavigate } from 'react-router-dom';
import { Button, Panel, PanelBody } from '../../components/common/UIComponents';
import { getMyProfile, type Profile } from '../../lib/api';
import { saveProfile } from '../../lib/workspaceApi';
import { formText, messageFor } from './forms';
import { useResource } from './useResource';
import { Field, inputClass, RequestError } from './WorkspaceUI';

export function StudentProfilePage({ onboarding = false }: { onboarding?: boolean }) {
  const { data, error, loading, reload } = useResource(getMyProfile);
  return (
    <div className="max-w-2xl space-y-4">
      <h2 className="text-xl font-extrabold text-charcoal-900">Academic profile</h2>
      {loading && <p role="status">Loading your profile…</p>}
      {error && <RequestError message={messageFor(error)} retry={reload} />}
      {data && <ProfileForm profile={data} onboarding={onboarding} />}
    </div>
  );
}

function ProfileForm({ profile, onboarding }: { profile: Profile; onboarding: boolean }) {
  const navigate = useNavigate();
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [saved, setSaved] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const year = formText(form, 'batch_year');
    const backlogs = formText(form, 'backlogs');
    const locations = formText(form, 'locations').split(',').map(value => value.trim()).filter(Boolean);
    setSaving(true);
    setError('');
    setSaved(false);
    try {
      await saveProfile({
        full_name: formText(form, 'full_name') || null,
        branch: formText(form, 'branch') || null,
        batch_year: year ? Number(year) : null,
        cgpa: formText(form, 'cgpa') || null,
        backlogs: backlogs ? Number(backlogs) : null,
        eligible_locations: locations.length ? locations : null,
      });
      if (onboarding) navigate('/onboarding/resume');
      else setSaved(true);
    } catch (failure) {
      setError(messageFor(failure));
    } finally {
      setSaving(false);
    }
  }

  return (
    <Panel>
      <PanelBody>
        <form onSubmit={submit} onChange={() => setSaved(false)} className="space-y-4">
          <div className="text-sm">
            <p className="font-medium text-charcoal-800">Account email</p>
            <p className="mt-1 break-all text-charcoal-600">{profile.email ?? 'Unavailable'}</p>
          </div>
          <fieldset disabled={saving} className="grid gap-4 sm:grid-cols-2">
            <Field label="Full name">
              <input name="full_name" className={inputClass} defaultValue={profile.full_name ?? ''} maxLength={200} required={onboarding} />
            </Field>
            <Field label="Branch or department">
              <input name="branch" className={inputClass} defaultValue={profile.branch ?? ''} maxLength={120} />
            </Field>
            <Field label="Graduation year">
              <input name="batch_year" className={inputClass} type="number" min="2000" max="2100" defaultValue={profile.batch_year ?? ''} />
            </Field>
            <Field label="CGPA out of 10">
              <input name="cgpa" className={inputClass} type="number" min="0" max="10" step="0.01" defaultValue={profile.cgpa ?? ''} />
            </Field>
            <Field label="Backlogs">
              <input name="backlogs" className={inputClass} type="number" min="0" max="2147483647" defaultValue={profile.backlogs ?? ''} />
            </Field>
            <Field label="Eligible locations (comma-separated)">
              <input name="locations" className={inputClass} defaultValue={profile.eligible_locations?.join(', ') ?? ''} />
            </Field>
          </fieldset>
          {error && <RequestError message={error} />}
          {saved && <p role="status" className="text-sm text-emerald-800">Profile saved.</p>}
          <Button type="submit" disabled={saving}>{saving ? 'Saving…' : onboarding ? 'Continue to resume' : 'Save profile'}</Button>
        </form>
      </PanelBody>
    </Panel>
  );
}
