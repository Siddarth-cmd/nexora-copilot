import { useEffect, useState, type FormEvent } from 'react';
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom';
import { Button } from '../../components/common/UIComponents';
import { addFact, archiveFact, editFact, loadWorkspace, patchProfile, type Fact, type Workspace } from '../../lib/workspaceApi';
import { useResource } from './useResource';
import { Field, inputClass, RequestError } from './WorkspaceUI';
import { FactCard, ResumeWorkspacePage } from './ResumeWorkspacePage';
import { messageFor } from './forms';
import { academic, basic, fieldsFrom, preferences, records, sectionNames, setupPath, steps, type Spec } from './careerFields';

const panel = 'rounded-xl border border-charcoal-200 bg-white p-5 space-y-4 min-w-0';
const title = 'text-lg font-bold text-navy-900';

export function Coverage({ view }: {view: Workspace}) {
  const { completeness: score, counts, profile } = view;
  return <section className={panel}>
    <div className="flex flex-wrap items-center justify-between gap-2">
      <h3 className={title}>Profile completeness</h3>
      <strong className="text-xl text-steel-700">{score.percentage}%</strong>
    </div>
    <progress className="w-full accent-emerald-700" aria-label="Profile completeness" value={score.percentage} max="100" />
    <p className="text-sm">{[profile.details.degree, profile.branch, profile.details.institution, profile.batch_year].filter(Boolean).join(' · ')}</p>
    <div className="flex flex-wrap gap-4 text-sm">
      {Object.entries(sectionNames).map(([k,label]) => <span key={k}>{label} <strong>{counts[k]}</strong></span>)}
    </div>
    <p className="text-xs text-charcoal-600">{score.explanation}</p>
    {score.completed.length > 0 && <p className="text-sm">Complete: {score.completed.join(', ')}</p>}
    <ul className="list-disc pl-5 text-sm space-y-1">{score.recommendations.map(t => <li key={t}>{t}</li>)}</ul>
    {profile.onboarding_step === 6 ? <p className="text-emerald-800 text-sm">Onboarding complete</p> :
      <Link className="inline-block underline text-sm" to={setupPath(profile.onboarding_step)}>Continue onboarding · Step {profile.onboarding_step} of 5</Link>}
  </section>;
}

function Inputs({ specs, values, view }: {specs: Spec[]; values: Record<string,unknown>; view: Workspace}) {
  return <div className="grid gap-4 sm:grid-cols-2">
    {specs.map(([key,label,kind='text',required]) => {
      const value = values[key];
      const attrs = { name:key, required, className:inputClass, defaultValue:Array.isArray(value) ? value.join(', ') : String(value ?? '') };
      if (kind === 'modes' || kind === 'projects') {
        const choices = kind === 'modes' ? ['Remote','Hybrid','On-site'].map(v => ({id:v,text:v}))
          : view.facts.filter(f => f.type === 'project' && f.status === 'confirmed').map(f => ({id:f.id,text:String(f.data.name ?? f.data.title)}));
        return <fieldset key={key} className="text-sm space-y-1"><legend className="font-medium">{label}</legend>
          {!choices.length && <p>Add a project to link it here.</p>}
          {choices.map(c => <label className="block" key={c.id}><input name={key} type="checkbox" value={c.id} defaultChecked={Array.isArray(value) && value.includes(c.id)} /> {c.text}</label>)}
        </fieldset>;
      }
      return <Field key={key} label={label}>
        {kind === 'long' ? <textarea {...attrs} rows={3} maxLength={2000} /> :
          kind === 'check' ? <input className="ml-2" type="checkbox" name={key} defaultChecked={Boolean(value)} /> :
          kind.includes('|') ? <select {...attrs}><option value="">Choose</option>{kind.split('|').map(o => <option key={o}>{o}</option>)}</select> :
          <input {...attrs} type={kind === 'list' ? 'text' : kind} placeholder={kind === 'list' ? 'Separate with commas' : undefined}
            step={['cgpa','grading_scale'].includes(key) ? '0.01' : undefined} />}
      </Field>;
    })}
  </div>;
}

function Editor({ view, kind, fact, next, done, cancel }: {
  view: Workspace; kind: string; fact?: Fact; next?: number; done: () => void; cancel?: () => void;
}) {
  const [busy,setBusy] = useState(false);
  const [error,setError] = useState('');
  const [dirty,setDirty] = useState(false);
  // Pin the version to the form, even if a different section refreshes.
  const [p] = useState(view.profile);
  const personal = kind === 'profile';
  const goals = kind === 'preferences';
  const values = fact?.data ?? (personal ? {...p,...p.details} : goals ? {...p.preferences,eligible_locations:p.eligible_locations} : {});
  useEffect(() => {
    if (!dirty) return;
    function guard(e: BeforeUnloadEvent) { e.preventDefault(); e.returnValue = true; }
    window.addEventListener('beforeunload',guard);
    return () => window.removeEventListener('beforeunload',guard);
  },[dirty]);
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (busy) return;
    const form = new FormData(e.currentTarget);
    setBusy(true);
    setError('');
    try {
      if (personal) {
        const {full_name,branch,batch_year,cgpa,grading_scale,backlogs,...details} = fieldsFrom(form,[...basic,...academic]);
        await patchProfile({full_name,branch,batch_year,cgpa,grading_scale,backlogs,details,onboarding_step:next},p.updated_at);
      } else if (goals) {
        const {eligible_locations,...prefs} = fieldsFrom(form,preferences);
        await patchProfile({eligible_locations:(eligible_locations as string[]).length ? eligible_locations : null,preferences:prefs,onboarding_step:next},p.updated_at);
      } else {
        const data = fieldsFrom(form, records[kind]);
        if (fact) await editFact(fact.id,{...fact.data,...data},fact.revision);
        else await addFact(kind,data);
      }
      setDirty(false);
      done();
    } catch (failure) {
      setError(failure instanceof Error && failure.message.startsWith('Enter ') ? failure.message : messageFor(failure));
    } finally { setBusy(false); }
  }
  return <form className={panel} onSubmit={submit} onChange={() => setDirty(true)}>
    <fieldset disabled={busy} className="space-y-4 min-w-0">
      <h2 className={title}>{personal ? 'Personal information' : goals ? 'Career preferences' : (fact ? 'Edit ' : 'Add ') + kind}</h2>
      {personal && <><p className="text-sm break-all">Account email · {p.email}</p>
        <Inputs specs={basic} values={values} view={view} /><h3 className={title}>Academic information</h3></>}
      {goals && <p className="text-sm">All preferences are optional. You can change them at any time.</p>}
      <Inputs specs={personal ? academic : goals ? preferences : records[kind]} values={values} view={view} />
      {error && <RequestError message={error} />}
      <div className="flex flex-wrap gap-2">
        <Button type="submit">{busy ? 'Saving...' : next ? 'Save and continue' : 'Save ' + kind}</Button>
        {cancel && <Button type="button" variant="outline" onClick={cancel}>Cancel</Button>}
      </div>
    </fieldset>
  </form>;
}

const recordHints: Record<string, string> = {
  skill: 'Include tools or techniques you can demonstrate.',
  project: 'Describe what you built and your contribution.',
  experience: 'Include internships, part-time work or volunteering.',
  certification: 'Include the issuer and date for each credential.',
  achievement: 'Include awards, competition results or published work.',
};

function RecordSection({kind,view,reload}: {kind:string;view:Workspace;reload:()=>void}) {
  const [editing,setEditing]=useState<Fact | 'new'>();
  const [error,setError]=useState('');
  const [busy,setBusy]=useState(false);
  const rows=view.facts.filter(f=>f.type===kind);
  async function archive(f: Fact) {
    if (!window.confirm('Archive this record? It will no longer count toward your profile.')) return;
    setBusy(true);
    try { await archiveFact(f.id,f.revision); setError(''); reload(); }
    catch (failure) { setError(messageFor(failure)); }
    finally { setBusy(false); }
  }
  return <section className={panel}>
    <div className="flex flex-wrap items-center justify-between gap-2">
      <h3 className={title}>{sectionNames[kind]}</h3>
      {!editing && <Button size="sm" variant="outline" onClick={()=>setEditing('new')}>Add {kind}</Button>}
    </div>
    {!rows.length && !editing && <p className="text-sm text-charcoal-600">{recordHints[kind]}</p>}
    {error && <RequestError message={error} />}
    {editing && <Editor kind={kind} fact={editing==='new'?undefined:editing} view={view} cancel={()=>setEditing(undefined)} done={()=>{setEditing(undefined);reload();}} />}
    {rows.map(f=>f.source==='resume' ? <FactCard key={f.id+f.revision} fact={f} onChange={reload}/> :
      <article key={f.id} className="border-t border-charcoal-200 pt-3 text-sm space-y-2 break-words">
        <strong>{String(f.data.name ?? f.data.company ?? f.data.title ?? kind)}</strong>
        <p className="text-xs text-charcoal-600">Self-reported · Student confirmed · Revision {f.revision}</p>
        {Object.entries(f.data).filter(([k,v])=>!['name','company'].includes(k) && v && String(v)).map(([k,v])=>
          <p key={k}>{k.replaceAll('_',' ')} · {k==='projects' && Array.isArray(v) ? v.map(id=>view.facts.find(x=>x.id===id)?.data.name ?? 'Archived project').join(', ') : Array.isArray(v)?v.join(', '):String(v)}</p>)}
        <div className="flex gap-2">
          <Button size="sm" variant="outline" disabled={!!editing || busy} onClick={()=>setEditing(f)}>Edit {kind}</Button>
          <Button size="sm" variant="ghost" disabled={!!editing || busy} onClick={()=>void archive(f)}>Archive {kind}</Button>
        </div>
      </article>)}
  </section>;
}

export function StudentProfilePage({onboarding=false}:{onboarding?:boolean}) {
  const location=useLocation();
  const navigate=useNavigate();
  const {data:view,loading,error,reload}=useResource(loadWorkspace);
  const [saving,setSaving]=useState(false);
  const [notice,setNotice]=useState('');
  const [edit,setEdit]=useState('');
  if (!view) return error ? <RequestError message={messageFor(error)} retry={reload}/> : <p role="status">Loading your profile...</p>;
  const p=view.profile;
  const step=steps.indexOf(location.pathname.split('/').pop() ?? '')+1;
  if (onboarding && (!step || step>p.onboarding_step || p.onboarding_step===6)) return <Navigate replace to={setupPath(p.onboarding_step)} />;
  async function advance() {
    setSaving(true);
    try { await patchProfile({onboarding_step:step+1},p.updated_at); navigate(setupPath(step+1)); }
    catch (failure) {setNotice(messageFor(failure));}
    finally {setSaving(false);}
  }
  const sections=<>{Object.keys(sectionNames).map(k=><RecordSection key={k} kind={k} view={view} reload={reload}/>)}
    {view.facts.filter(f=>f.type==='education'||f.type==='professional').map(f=><FactCard key={f.id+f.revision} fact={f} onChange={reload}/>)}</>;
  if (onboarding) return <div className="space-y-5">
    {error && <RequestError message={messageFor(error)} retry={reload} />}
    {step<=2 ? <Editor key={step} view={view} kind={step===1?'profile':'preferences'} next={step+1} done={()=>navigate(setupPath(step+1))}/> :
      <>
        {step===3 && <><p>Resume upload is optional. You can also enter your details manually.</p><ResumeWorkspacePage/></>}
        {step===4 && <><h2 className={title}>Review your career records</h2><p>Add records or review extracted facts. Experience is optional.</p>{sections}</>}
        {step===5 && <><h2 className={title}>{p.full_name} · Profile summary</h2><Coverage view={view}/></>}
        {notice && <RequestError message={notice}/>}
        <Button disabled={saving || loading} onClick={()=>void advance()}>{saving?'Saving...':step===3?'Continue to review':step===4?'Review summary':'Complete onboarding'}</Button>
      </>}
    {step>1 && <Link className="block text-sm underline" to={setupPath(step-1)}>Back</Link>}
  </div>;
  return <div className="desk identity93 space-y-5">
    <h2 className="text-2xl font-bold">Career profile</h2>
    <div className="goal93"><div><small>PROFESSIONAL IDENTITY</small><h3>{p.full_name||'Your profile'}</h3></div><Link to="/app/resume">Review evidence →</Link></div>
    {loading && <p role="status">Refreshing...</p>}
    {notice && <p role="status">{notice}</p>}
    <Coverage view={view}/>
    {(['profile','preferences']).map(k=>edit===k ?
      <Editor key={k} view={view} kind={k} done={()=>{setNotice('Saved.');setEdit('');reload();}} cancel={()=>setEdit('')}/> :
      <section key={k} className={panel}>
        <div className="flex items-center flex-wrap justify-between gap-2"><h3 className={title}>{k==='profile'?'Personal and academic information':'Career preferences'}</h3>
          <Button size="sm" variant="outline" disabled={!!edit || loading} onClick={()=>{setEdit(k);setNotice('');}}>Edit {k}</Button></div>
        <dl className="grid gap-3 sm:grid-cols-2 text-sm">
          {(k==='profile'?[...basic,...academic]:preferences).map(([key,label])=>{
            const v=({...p,...p.details,...p.preferences} as Record<string,unknown>)[key];
            return v != null && String(v) ? <div key={key} className="break-words"><dt className="text-charcoal-600">{label}</dt><dd>{Array.isArray(v)?v.join(', '):String(v)}</dd></div>:null;
          })}
        </dl>
        {k==='profile' && <p className="text-sm break-all">{p.email}</p>}
      </section>)}
    {sections}
  </div>;
}
