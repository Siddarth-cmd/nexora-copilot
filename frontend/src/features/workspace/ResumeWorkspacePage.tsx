import { useEffect, useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { Button, Panel, PanelBody, PanelHeader } from '../../components/common/UIComponents';
import {
  archiveFact, confirmFact, editFact, listConsents, listFacts, listResumes, listResumeTasks,
  setResumeConsent, uploadResume, type Fact, type ResumeTask,
} from '../../lib/workspaceApi';
import { formText, messageFor } from './forms';
import { useResource } from './useResource';
import { Field, inputClass, RequestError } from './WorkspaceUI';

const MAX_RESUME_BYTES = 5 * 1024 * 1024;
const isProcessing = (task: ResumeTask) => task.status === 'queued' || task.status === 'running';

async function loadResumeWorkspace(signal: AbortSignal) {
  const tasks = await listResumeTasks(signal);
  const [consents, resumes, facts] = await Promise.all([
    listConsents(signal), listResumes(signal), listFacts(signal),
  ]);
  return {
    granted: consents.some(item => item.consent_type === 'resume_processing' && item.granted),
    resumes,
    tasks,
    facts: facts.filter(fact => fact.status !== 'archived'),
  };
}

export function ResumeWorkspacePage({ onboarding = false }: { onboarding?: boolean }) {
  const { data, error, loading, reload } = useResource(loadResumeWorkspace);
  const [actionError, setActionError] = useState('');
  const [busy, setBusy] = useState(false);
  const processing = data?.tasks.some(isProcessing) ?? false;

  useEffect(() => {
    if (!processing) return;
    const timer = window.setTimeout(reload, 2000);
    return () => window.clearTimeout(timer);
  }, [processing, reload, data]);

  async function changeConsent() {
    if (!data) return;
    setBusy(true);
    setActionError('');
    try {
      await setResumeConsent(!data.granted);
      reload();
    } catch (failure) {
      setActionError(messageFor(failure));
    } finally {
      setBusy(false);
    }
  }

  async function submitFile(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const file = new FormData(form).get('file');
    if (!(file instanceof File) || file.size === 0 || !/\.(pdf|docx)$/i.test(file.name)) {
      setActionError('Choose a PDF or DOCX resume.');
      return;
    }
    if (file.size > MAX_RESUME_BYTES) {
      setActionError('Choose a file no larger than 5 MiB.');
      return;
    }
    setBusy(true);
    setActionError('');
    try {
      await uploadResume(file, AbortSignal.timeout(90_000));
      form.reset();
      reload();
    } catch (failure) {
      setActionError(messageFor(failure));
      reload();
    } finally {
      setBusy(false);
    }
  }

  const visible = data?.resumes ?? [];
  const facts = data?.facts ?? [];

  return (
    <div className="max-w-3xl space-y-5">
      <h2 className="text-xl font-extrabold text-charcoal-900">Resume and extracted facts</h2>
      {loading && !data && <p role="status">Loading your resume workspace…</p>}
      {error && <RequestError message={messageFor(error)} retry={reload} />}
      {actionError && <RequestError message={actionError} />}
      {data && (
        <>
          <Panel>
            <PanelHeader title="Upload a resume" />
            <PanelBody className="space-y-4 text-sm">
              <p>Allow Nexora to read your resume and save extracted facts and source excerpts for your review. Nexora discards the original file after processing. If Gemini extraction is enabled, Nexora sends the resume text to Gemini.</p>
              {data.granted ? (
                <form className="space-y-3" onSubmit={submitFile}>
                  <Field label="Resume file (PDF or DOCX, up to 5 MiB)">
                    <input name="file" type="file" accept=".pdf,.docx" required disabled={busy || processing || loading} className={inputClass} />
                  </Field>
                  <div className="flex flex-wrap gap-2">
                    <Button type="submit" disabled={busy || processing || loading}>{busy ? 'Working…' : 'Upload resume'}</Button>
                    <Button type="button" variant="outline" disabled={busy || loading} onClick={changeConsent}>Withdraw consent</Button>
                  </div>
                </form>
              ) : (
                <Button disabled={busy || loading} onClick={changeConsent}>Allow resume processing</Button>
              )}
            </PanelBody>
          </Panel>
          {visible.length > 0 && (
            <Panel>
              <PanelHeader title="Upload history" />
              <PanelBody>
                <ul className="divide-y divide-charcoal-100 text-sm">
                  {visible.map(resume => {
                    const task = data.tasks.find(item => item.resource.id === resume.id);
                    return (
                      <li key={resume.id} className="py-3">
                        <p className="break-all font-semibold">{resume.filename}</p>
                        <p className="text-charcoal-600">
                          {Math.ceil(resume.size_bytes / 1024)} KB · {new Date(resume.created_at).toLocaleDateString()}
                          {task && (task.status === 'succeeded' ? ' · Processed' : task.status === 'failed' ? ' · Failed' : ' · Processing…')}
                        </p>
                        {task?.error && <p className="text-red-800">{task.error.message}</p>}
                      </li>
                    );
                  })}
                </ul>
              </PanelBody>
            </Panel>
          )}
          <Panel>
            <PanelHeader title="Review extracted facts" subtitle="Check each fact against its source before confirming it." />
            <PanelBody className="space-y-3">
              {facts.length === 0 && <p className="text-sm text-charcoal-600">Extracted facts will appear here after processing.</p>}
              {facts.map(fact => (
                <FactCard key={fact.id} fact={fact} onChange={reload} />
              ))}
            </PanelBody>
          </Panel>
        </>
      )}
      {onboarding && (
        <div className="flex flex-wrap justify-between gap-3 text-sm font-bold text-steel-700">
          <Link className="underline" to="/onboarding/profile">Back to academic profile</Link>
          <Link className="underline" to="/app/dashboard">Continue to dashboard</Link>
        </div>
      )}
    </div>
  );
}

const fieldLabel = (key: string) => key.replaceAll('_', ' ').replace(/^./, value => value.toUpperCase());

function FactCard({ fact, onChange }: { fact: Fact; onChange: () => void }) {
  const [editing, setEditing] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const fields = Object.entries(fact.data).filter(([, value]) =>
    value == null || typeof value === 'string' || typeof value === 'number' ||
      (Array.isArray(value) && value.every(item => typeof item === 'string')),
  );

  async function run(action: () => Promise<unknown>) {
    setBusy(true);
    setError('');
    try {
      await action();
      setEditing(false);
      onChange();
    } catch (failure) {
      setError(messageFor(failure));
    } finally {
      setBusy(false);
    }
  }

  function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const changes = Object.fromEntries(fields.map(([key, value]) => {
      const text = formText(form, key);
      if (Array.isArray(value)) return [key, text.split('\n').map(line => line.trim()).filter(Boolean)];
      if (!text) return [key, null];
      return [key, typeof value === 'number' ? Number(text) : text];
    }));
    void run(() => editFact(fact.id, { ...fact.data, ...changes }));
  }

  return (
    <article className="space-y-3 rounded-lg border border-charcoal-200 p-4 text-sm">
      <div className="flex flex-wrap justify-between gap-2">
        <h3 className="font-bold">{fieldLabel(fact.type)}</h3>
        <span className={fact.status === 'confirmed' ? 'text-emerald-800' : 'text-ochre-800'}>
          {fact.status === 'confirmed' ? 'Confirmed' : 'Needs confirmation'}
        </span>
      </div>
      {fact.source_ref?.excerpt && (
        <blockquote className="whitespace-pre-wrap break-words border-l-2 border-steel-300 pl-3 text-charcoal-600">
          {fact.source_ref.excerpt}
        </blockquote>
      )}
      {error && <RequestError message={error} />}
      {editing ? (
        <form onSubmit={save} className="space-y-3">
          {fields.map(([key, value]) => (
            <Field key={key} label={fieldLabel(key) + (Array.isArray(value) ? ' (one per line)' : '')}>
              {Array.isArray(value) ? (
                <textarea name={key} className={inputClass} defaultValue={value.join('\n')} rows={2} />
              ) : (
                <input name={key} className={inputClass} defaultValue={String(value ?? '')} type={typeof value === 'number' ? 'number' : 'text'} step="any" />
              )}
            </Field>
          ))}
          <div className="flex gap-2">
            <Button size="sm" type="submit" disabled={busy}>Save correction</Button>
            <Button size="sm" type="button" variant="outline" disabled={busy} onClick={() => setEditing(false)}>Cancel</Button>
          </div>
        </form>
      ) : (
        <>
          <dl className="grid gap-2 sm:grid-cols-2">
            {Object.entries(fact.data).filter(([, value]) => value != null && (!Array.isArray(value) || value.length > 0)).map(([key, value]) => (
              <div key={key} className="min-w-0">
                <dt className="font-medium text-charcoal-700">{fieldLabel(key)}</dt>
                <dd className="break-words">{Array.isArray(value) ? value.join(', ') : typeof value === 'object' ? JSON.stringify(value) : String(value)}</dd>
              </div>
            ))}
          </dl>
          <div className="flex flex-wrap gap-2">
            {fact.status === 'pending_confirmation' && (
              <Button size="sm" disabled={busy} onClick={() => run(() => confirmFact(fact.id))}>Confirm fact</Button>
            )}
            {fields.length > 0 && <Button size="sm" variant="outline" disabled={busy} onClick={() => setEditing(true)}>Correct fact</Button>}
            <Button size="sm" variant="outline" disabled={busy} onClick={() => run(() => archiveFact(fact.id))}>Archive fact</Button>
          </div>
        </>
      )}
    </article>
  );
}
