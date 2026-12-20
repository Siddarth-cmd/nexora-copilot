import {apiFetch} from '../../lib/api';
import {ProviderLabel} from '../workspace/AISettings';
import { requiresDecision, bulkCandidates, visibleFacts } from './resumeReview';
import { useEffect, useState, type FormEvent } from 'react';
import { Button, Panel, PanelBody, PanelHeader } from '../../components/common/UIComponents';
import {
  versionAction, resolveFact, historyFor, confirmGroup, archiveFact, confirmFact, editFact, listConsents, listFacts, listResumes, listResumeTasks,
  setResumeConsent, uploadResume, type Fact, type ResumeTask,
} from '../../lib/workspaceApi';
import { formText, messageFor } from './forms';
import { useResource } from './useResource';
import { Field, inputClass, RequestError } from './WorkspaceUI';

const MAX_RESUME_BYTES = 5 * 1024 * 1024;
const isProcessing = (task: ResumeTask) => task.status === 'queued' || task.status === 'running';

async function loadResumeWorkspace(signal: AbortSignal) {
  const tasks = await listResumeTasks(signal);
  const [consents, resumes, facts, retired] = await Promise.all([
    listConsents(signal), listResumes(signal), listFacts(signal), listFacts(signal,true),
  ]);
  return {
    granted: consents.some(item => item.consent_type === 'resume_processing' && item.granted),
    resumes,
    tasks,
    facts: [...facts,...retired].filter(fact => fact.source === 'resume'),
  };
}

export function ResumeWorkspacePage() {
  const { data, error, loading, reload } = useResource(loadResumeWorkspace);
  const [actionError, setActionError] = useState('');
  const [busy, setBusy] = useState(false);
  const [notice,setNotice]=useState('');
  const [search,setSearch]=useState('');
  const [review,setReview]=useState('');
  const [version,setVersion]=useState('');
  const [category,setCategory]=useState('');
  const [archived,setArchived]=useState(false);
  async function act(action:()=>Promise<unknown>){
    setBusy(true);setActionError('');
    try{await action();reload()}catch(e){setActionError(messageFor(e))}finally{setBusy(false)}
  }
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
    if (!(file instanceof File) || file.size === 0 || !/\.(pdf|docx|png|jpe?g)$/i.test(file.name)) {
      setActionError('Choose a PDF, DOCX, PNG or JPEG resume.');
      return;
    }
    if (file.size > MAX_RESUME_BYTES) {
      setActionError('Choose a file no larger than 5 MiB.');
      return;
    }
    setBusy(true);
    setActionError('');
    try {
      const result=await uploadResume(file, AbortSignal.timeout(90_000),new FormData(form).has('assist'));
      setNotice(result.duplicate?'Duplicate document. Showing the existing version.':'Upload received.');
      setVersion(result.resume.id);setCategory('');setArchived(false);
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
  const rows=visibleFacts(data?.facts??[],version,archived);
  const facts=rows.filter(f=>(!category||f.type===category)&&(!review||f.status===review)&&JSON.stringify(f.data).toLowerCase().includes(search.toLowerCase().trim())).sort((a,b)=>a.type.localeCompare(b.type));
  const pending=bulkCandidates(facts);

  return (
    <div className="desk evidence93 space-y-5">
      <h2 className="text-xl font-extrabold text-charcoal-900">Resume and extracted facts</h2>
      {loading && !data && <p role="status">Loading your resume workspace…</p>}
      {error && <RequestError message={messageFor(error)} retry={reload} />}
      {actionError && <RequestError message={actionError} />}
      {data && (
        <>
          <Panel>
            <PanelHeader title="Upload a resume" />
            <PanelBody className="space-y-4 text-sm">
              <p>Allow Nexora to read your resume and save extracted facts and source excerpts for your review. Nexora discards the original file after processing. Local extraction is the default. Scans use local OCR where available. Review the recognized text.</p>
              {data.granted ? (
                <form className="space-y-3" onSubmit={submitFile}>
                  <label className="block"><input type="checkbox" name="assist"/> Request <ProviderLabel/> extraction from resume sections with AI consent. Remove personal details before uploading.</label>
                  <div className="resume-dropzone" onDragOver={e=>e.preventDefault()} onDrop={e=>{e.preventDefault();if(busy||processing||loading)return;const input=e.currentTarget.querySelector<HTMLInputElement>("input[type=file]");if(input&&e.dataTransfer.files.length===1)input.files=e.dataTransfer.files;}}><Field label="Resume file (PDF, DOCX, PNG or JPEG, up to 5 MiB)">
                    <input name="file" type="file" accept=".pdf,.docx,.png,.jpg,.jpeg" required disabled={busy || processing || loading} className={inputClass} />
                  </Field><p className="text-xs text-charcoal-600">Drop a file here or use the file picker.</p></div>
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
          <p role="status">{notice} {processing?'Processing resume…':''}</p>
          {!visible.length&&<p className="text-sm text-charcoal-600">No resumes uploaded yet.</p>}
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
                        <p>{resume.active?'Active ':''}{resume.archived_at?'Archived ':''}{resume.report.mode} · {resume.report.items?.length??0} findings</p>
                        {resume.report.warnings?.map(w=><p key={w}>{w}</p>)}
                        {!!resume.report.qualification_observations?.length&&<details>
                          <summary>Qualification context excluded from automatic extraction</summary>
                          {resume.report.qualification_observations.map((note,i)=><p key={i}>{note.kind} · {note.location} · {note.excerpt}</p>)}
                        </details>}
                        <div className="flex flex-wrap gap-2 mt-2">
                          <Button size="sm" variant="outline" onClick={()=>{setVersion(resume.id);setCategory('');setArchived(false)}}>Review version</Button>
                          {(resume.archived_at?['restore']:resume.active?['archive']:task?.status==='succeeded'?['activate','archive']:['archive']).map(a=><Button key={a} size="sm" variant="outline" disabled={busy||processing} onClick={()=>act(()=>versionAction(resume.id,a))}>{fieldLabel(a)}</Button>)}
                          {!resume.report.items?.length&&<Button disabled={busy||processing} size="sm" variant="outline" onClick={()=>{if(window.confirm('Delete this upload record?'))void act(async()=>{await versionAction(resume.id,'delete');setVersion('')})}}>Delete</Button>}
                        </div>
                        <details><summary>Comparison at upload</summary>{resume.report.items?.map((item,i)=><p key={i}>{item.type} · {item.label} · {item.relation}</p>)}</details>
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
              <p className="break-all">{visible.find(v=>v.id===version)?.filename??'All versions'}</p>
              <div className="flex gap-2 flex-wrap">
                <Button size="sm" variant="outline" onClick={()=>{setVersion('');setCategory('')}}>All versions</Button>
                <input type="search" aria-label="Search facts" placeholder="Search facts" value={search} onChange={e=>setSearch(e.target.value)}/>
                <select aria-label="Review status" value={review} onChange={e=>setReview(e.target.value)}><option value="">All statuses</option>{[...new Set(rows.map(f=>f.status))].map(s=><option key={s}>{s}</option>)}</select>
                <select aria-label="Fact category" value={category} onChange={e=>setCategory(e.target.value)}><option value="">All categories</option>{[...new Set(rows.map(f=>f.type))].map(t=><option key={t}>{t}</option>)}</select>
                <Button size="sm" variant="outline" onClick={()=>{setArchived(!archived);setCategory('');setReview('');setSearch('')}}>{archived?'Current facts':'Archived facts'}</Button>
                {pending.length>1&&<Button disabled={busy} size="sm" onClick={()=>{if(window.confirm('Confirm these '+pending.length+' new facts after reviewing the evidence?'))void act(()=>confirmGroup(pending))}}>Confirm {pending.length} new facts</Button>}
              </div>
              {facts.length === 0 && <p className="text-sm text-charcoal-600">{rows.length?'No facts match these filters.':'Extracted facts will appear here after processing.'}</p>}
              {facts.map(fact => (
                <FactCard key={fact.id + ':' + fact.revision} fact={fact} onChange={reload} />
              ))}
            </PanelBody>
          </Panel>
        </>
      )}
    </div>
  );
}

const fieldLabel = (key: string) => key.replaceAll('_', ' ').replace(/^./, value => value.toUpperCase());

export function FactCard({ fact, onChange }: { fact: Fact; onChange: () => void }) {
  const [editing, setEditing] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [history,setHistory]=useState<Awaited<ReturnType<typeof historyFor>>>([]);
  const ref=fact.source_ref;
  const conflict=requiresDecision(fact);
  useEffect(()=>{
    if(!editing)return;
    function warn(e:BeforeUnloadEvent){e.preventDefault();e.returnValue=true}
    function guard(e:MouseEvent){
      if(e.target instanceof Element&&e.target.closest('a[href]')&&!window.confirm('Discard unsaved fact corrections?')){e.preventDefault();e.stopPropagation()}
    }
    document.addEventListener('click',guard,true);
    window.addEventListener('beforeunload',warn);
    return ()=>{window.removeEventListener('beforeunload',warn);document.removeEventListener('click',guard,true)}
  },[editing]);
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
    void run(() => editFact(fact.id, { ...fact.data, ...changes }, fact.revision));
  }

  return (
    <article className="fact93 space-y-3 text-sm">
      <div className="flex flex-wrap justify-between gap-2">
        <h3 className="font-bold">{fieldLabel(fact.type)} · Resume · Revision {fact.revision}</h3>
        <span className={fact.status === 'confirmed' ? 'text-emerald-800' : 'text-ochre-800'}>
          {fact.status === 'confirmed' ? 'Confirmed' : fact.status==='archived'?'Archived':String(fact.status)==='rejected'?'Rejected':'Needs confirmation'}
        </span>
      </div>
      <p className="break-words text-xs">{ref?.filename} · {ref?.section} · {ref?.page?'Page '+ref.page:''} {ref?.locations?.join(', ')} · {ref?.method} · {fact.confidence} confidence · {ref?.extracted_at&&new Date(ref.extracted_at).toLocaleString()}</p>
      {ref?.existing&&<div className="bg-amber-50 rounded p-3 break-words"><strong>{ref.relation} · Existing at upload</strong>{Object.entries(ref.existing).filter(([,v])=>String(v??'')).map(([k,v])=><p key={k}>{fieldLabel(k)} · {String(v)}</p>)}<strong>Incoming evidence</strong></div>}
      <details onToggle={e=>{if(e.currentTarget.open)historyFor(fact.id).then(setHistory).catch(e=>setError(messageFor(e)))}}><summary>Revision history</summary>
        {history.map(h=><p className="break-words" key={h.revision}>Revision {h.revision} · {new Date(h.created_at).toLocaleString()} · {Object.values(h.data).filter(Boolean).join(', ')}</p>)}
        {fact.decisions?.map((d,i)=><p key={i}>{d.action} · {new Date(d.at).toLocaleString()}</p>)}
      </details>
      {fact.source_ref?.excerpt && (
        <blockquote className="whitespace-pre-wrap break-words border-l-2 border-steel-300 pl-3 text-charcoal-600">
          <small className="block font-semibold">Source excerpt</small>{fact.source_ref.excerpt}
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
            {fact.status==='pending_confirmation'&&
              (conflict?[['keep','Keep existing'],['separate','Keep both'],...(ref?.target_id?[['accept','Accept replacement'],['merge','Merge compatible fields']]:[]),['reject','Reject candidate']]:[['reject','Reject candidate']]).map(([action,label])=>
              <Button key={action} size="sm" variant="outline" disabled={busy} onClick={()=>run(()=>resolveFact(fact,action))}>{label}</Button>)}
            {!conflict&&fact.status === 'pending_confirmation' && (
              <Button size="sm" disabled={busy} onClick={() => run(() => confirmFact(fact.id, fact.revision))}>Confirm fact</Button>
            )}
            {fact.status==="archived"&&<Button size="sm" variant="outline" disabled={busy} onClick={()=>run(()=>apiFetch('/api/v1/profile/facts/'+fact.id+'/restore?expected_revision='+fact.revision,{method:'POST'}))}>Restore for review</Button>}
            {fact.status!=="archived"&&fields.length > 0 && <Button size="sm" variant="outline" disabled={busy} onClick={() => setEditing(true)}>Correct fact</Button>}
            {fact.status!=="archived"&&<Button size="sm" variant="outline" disabled={busy} onClick={() => run(() => archiveFact(fact.id, fact.revision))}>Archive fact</Button>}
          </div>
        </>
      )}
    </article>
  );
}
