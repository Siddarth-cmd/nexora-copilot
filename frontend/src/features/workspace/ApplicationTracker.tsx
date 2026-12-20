import { useCallback, useState, type FormEvent } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { Button, Panel, PanelBody, PanelHeader, StageBadge } from '../../components/common/UIComponents';
import {
  applicationStages, createApplication, getApplication, listApplications, updateApplication, moveApplication,
  type ApplicationDetail, type ApplicationInput, type Stage, type TrackedApplication,
} from '../../lib/workspaceApi';
import { ApiError } from '../../lib/api';
import { formatDeadline, formText, messageFor } from './forms';
import { ApplicationWorkspace } from './ApplicationWorkspace';
import { getAnalytics } from '../../lib/applicationWorkflow';
import { useResource } from './useResource';
import { Field, inputClass, RequestError } from './WorkspaceUI';

function StageField({ stage = 'Interested', allowed }: { stage?: Stage; allowed?: Stage[] }) {
  return (
    <Field label="Stage">
      <select name="stage" defaultValue={stage} className={inputClass}>
        {applicationStages.filter(value => stage === value || (allowed ? allowed.includes(value) : ['Interested','Preparing'].includes(value))).map(value => <option key={value}>{value}</option>)}
      </select>
    </Field>
  );
}

function applicationInput(form: FormData): ApplicationInput {
  return {
    company: formText(form, 'company'),
    role: formText(form, 'role'),
    deadline: formText(form, 'deadline') || null,
    posting_url: formText(form, 'posting_url') || null,
    stage: formText(form, 'stage') as Stage,
    note: formText(form, 'note') || null,
  };
}

function ApplicationFields({ application, disabled }: { application?: ApplicationDetail; disabled: boolean }) {
  return (
    <fieldset disabled={disabled} className="grid gap-4 sm:grid-cols-2">
      <Field label="Company">
        <input name="company" defaultValue={application?.company} required maxLength={200} className={inputClass} />
      </Field>
      <Field label="Role">
        <input name="role" defaultValue={application?.role} required maxLength={200} className={inputClass} />
      </Field>
      <StageField stage={application?.stage} allowed={application?.allowed_stages} />
      <Field label="Deadline (optional)">
        <input name="deadline" defaultValue={application?.deadline ?? ''} type="date" className={inputClass} />
      </Field>
      <div className="sm:col-span-2">
        <Field label="Job posting URL (optional)">
          <input name="posting_url" defaultValue={application?.posting_url ?? ''} type="url" maxLength={2048} className={inputClass} placeholder="https://" />
        </Field>
      </div>
      <div className="sm:col-span-2">
        <Field label="Note (optional)"><textarea name="note" maxLength={1000} rows={3} className={inputClass} /></Field>
      </div>
    </fieldset>
  );
}

export function ApplicationList({ applications }: { applications: TrackedApplication[] }) {
  return (
    <ul className="divide-y divide-charcoal-100">
      {applications.map(app => (
        <li key={app.id}>
          <Link to={'/app/applications/' + app.id} className="flex flex-wrap items-center justify-between gap-3 rounded-md px-2 py-3 text-sm hover:bg-canvas-50">
            <div className="min-w-0 break-words">
              <p className="font-bold text-charcoal-900">{app.role}</p>
              <p className="text-charcoal-600">{app.company}</p>
            </div>
            <div className="flex flex-wrap items-center gap-3">
              {app.deadline && <span className="text-charcoal-600">Due {formatDeadline(app.deadline)}</span>}
              <StageBadge stage={app.stage} />
            </div>
          </Link>
        </li>
      ))}
    </ul>
  );
}

export function ApplicationTrackerPage() {
  const { data, error, loading, reload } = useResource(listApplications);
  const [query, setQuery] = useState('');
  const [layout,setLayout]=useState('list');
  const [moveError,setMoveError]=useState('');
  const [moving,setMoving]=useState(false);
  const [stageFilter,setStageFilter]=useState('');
  const [employment,setEmployment]=useState('');
  const [eligibility,setEligibility]=useState('');
  const [company,setCompany]=useState('');
  const [archive,setArchive]=useState('active');
  const [deadline,setDeadline]=useState('');
  const [followup,setFollowup]=useState(false);
  const [sort,setSort]=useState('recent');
  const analytics=useResource(getAnalytics);
  const needle = query.trim().toLowerCase();
  const scoped = data?.filter(app => {
    const row=analytics.data?.applications.find(a=>a.id===app.id);
    return [app.company,app.role,app.stage].some(value=>value.toLowerCase().includes(needle))
      && (!company||app.company===company)
      && (!employment||row?.employment===employment) && (!eligibility||row?.eligibility===eligibility) && (archive==='all'||Boolean(row?.archived)===(archive==='archived'))
      && (!deadline||Boolean(app.deadline&&app.deadline<=deadline))
      && (!followup||Boolean(row?.followups.some(t=>t.status==='pending')));
  }).sort((a,b)=>sort==='company'?a.company.localeCompare(b.company):sort==='deadline'?(a.deadline??'9999').localeCompare(b.deadline??'9999'):b.updated_at.localeCompare(a.updated_at));

  const matches=scoped?.filter(a=>!stageFilter||a.stage===stageFilter);
  return (
    <div className="space-y-5 desk tracker">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-xl font-extrabold text-charcoal-900">Application tracker</h2>
        <Link to="/app/applications/new" className="rounded-md bg-navy-900 px-4 py-2 text-sm font-bold text-white hover:bg-navy-800">Add application</Link>
      </div>
      {loading && <p role="status">Loading applications…</p>}
      {error && <RequestError message={messageFor(error)} retry={reload} />}
      {data && (
        <Panel>
          <PanelBody className="space-y-3">
            {data.length === 0 && <div className="next93"><small>APPLICATION PIPELINE</small><h3>Start with a shortlist</h3><p>Add a role you’re considering or have applied for to start tracking it.</p><Link to="/app/jobs">Explore opportunities →</Link></div>}
            {data.length>0&&<nav aria-label="Pipeline stages" className="stagebar">{['',...applicationStages.filter(s=>stageFilter===s||scoped?.some(a=>a.stage===s))].map(s=><button key={s} aria-pressed={stageFilter===s} onClick={()=>setStageFilter(s)}>{s||'All stages'} <b>{scoped?.filter(a=>!s||a.stage===s).length}</b></button>)}</nav>}
            {data.length > 0 && (
              <Field label="Search applications">
                <input type="search" value={query} onChange={event => setQuery(event.target.value)} className={inputClass} placeholder="Company, role, or stage" />
              </Field>
            )}
            {matches?.length === 0 && data.length > 0 && <p className="text-sm text-charcoal-600">No applications match your search.</p>}
            {data.length>0&&<div className="grid gap-2 sm:grid-cols-3">
              <Button onClick={()=>setLayout(layout==='list'?'kanban':'list')}>{layout==='list'?'Kanban view':'List view'}</Button>
              <select aria-label="Filter stage" className={inputClass} value={stageFilter} onChange={e=>setStageFilter(e.target.value)}><option value="">All stages</option>{applicationStages.map(s=><option key={s}>{s}</option>)}</select>
              <details className="filters93"><summary>More filters & sorting</summary><div className="grid gap-3 mt-3">
              <select aria-label="Filter company" className={inputClass} value={company} onChange={e=>setCompany(e.target.value)}><option value="">All companies</option>{Array.from(new Set(data.map(a=>a.company))).map(s=><option key={s}>{s}</option>)}</select>
              <select aria-label="Filter employment type" className={inputClass} value={employment} onChange={e=>setEmployment(e.target.value)}><option value="">All employment types</option>{Array.from(new Set(analytics.data?.applications.map(a=>a.employment).filter(Boolean))).map(s=><option key={s}>{s}</option>)}</select>
              <select aria-label="Filter eligibility" className={inputClass} value={eligibility} onChange={e=>setEligibility(e.target.value)}><option value="">All eligibility results</option>{["Eligible","Uncertain","Ineligible"].map(s=><option key={s}>{s}</option>)}</select>
              <select aria-label="Archive filter" className={inputClass} value={archive} onChange={e=>setArchive(e.target.value)}><option value="active">Active</option><option value="archived">Archived</option><option value="all">All records</option></select>
              <select aria-label="Sort" className={inputClass} value={sort} onChange={e=>setSort(e.target.value)}><option value="recent">Recent activity</option><option value="company">Company</option><option value="deadline">Deadline</option></select>
              <Field label="Deadline by"><input type="date" className={inputClass} value={deadline} onChange={e=>setDeadline(e.target.value)}/></Field>
              <label><input type="checkbox" checked={followup} onChange={e=>setFollowup(e.target.checked)}/> Pending follow-ups</label></div></details>
            </div>}
            {moveError&&<RequestError message={moveError} retry={()=>{reload();analytics.reload();}}/>}
            {matches && (layout==='list'?<ApplicationList applications={matches}/>:<div className="board93">{applicationStages.map(stage=><section key={stage} className="border rounded p-2"><h3 className="font-bold text-sm">{stage}</h3>{!matches.some(a=>a.stage===stage)&&<small>No roles here yet</small>}{matches.filter(a=>a.stage===stage).map(app=><div key={app.id} className="border rounded p-2 mt-2">
                <ApplicationList applications={[app]}/>
                {analytics.data?.applications.find(a=>a.id===app.id)?.transitions.length ? <select aria-label={'Move '+app.role} className={inputClass} value="" disabled={moving} onChange={e=>{const next=e.target.value as Stage;if(!next)return;setMoving(true);setMoveError('');void moveApplication(app.id,next,app.updated_at).then(()=>{reload();analytics.reload();}).catch(f=>setMoveError(messageFor(f))).finally(()=>setMoving(false));}}><option value="">Move stage…</option>{analytics.data.applications.find(a=>a.id===app.id)?.transitions.map(s=><option key={s}>{s}</option>)}</select>:null}
              </div>)}</section>)}</div>)}
          </PanelBody>
        </Panel>
      )}
    </div>
  );
}

export function NewApplicationPage() {
  const navigate = useNavigate();
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setError('');
    setSaving(true);
    try {
      const application = await createApplication(applicationInput(form));
      navigate('/app/applications/' + application.id, { replace: true });
    } catch (failure) {
      setError(messageFor(failure));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="desk max-w-2xl space-y-4">
      <Link className="text-sm font-semibold text-steel-700 underline" to="/app/applications">Back to applications</Link>
      <h2 className="text-xl font-extrabold text-charcoal-900">Add application</h2>
      <Panel>
        <PanelBody>
          <form onSubmit={submit} className="space-y-4">
            <ApplicationFields disabled={saving} />
            {error && <RequestError message={error} />}
            <Button type="submit" disabled={saving}>{saving ? 'Saving…' : 'Save application'}</Button>
          </form>
        </PanelBody>
      </Panel>
    </div>
  );
}

export function ApplicationDetailPage() {
  const { applicationId = '' } = useParams();
  const load = useCallback((signal: AbortSignal) => getApplication(applicationId, signal), [applicationId]);
  const { data, error, loading, reload } = useResource(load);
  return (
    <div className="desk max-w-3xl space-y-4">
      <Link className="text-sm font-semibold text-steel-700 underline" to="/app/applications">Back to applications</Link>
      {loading && <p role="status">Loading application…</p>}
      {error && <RequestError message={messageFor(error)} retry={reload} />}
      {data && <ApplicationRecord key={data.id + data.updated_at} initial={data} reload={reload} loading={loading} />}
    </div>
  );
}

function ApplicationRecord({ initial, reload, loading }: {
  initial: ApplicationDetail;
  reload: () => void;
  loading: boolean;
}) {
  const [application, setApplication] = useState(initial);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<{ message: string; stale: boolean }>();
  const [saved, setSaved] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = applicationInput(new FormData(form));
    setSaving(true);
    setSaved(false);
    setError(undefined);
    try {
      const updated = await updateApplication(
        application.id, data, application.updated_at,
      );
      form.reset();
      setApplication(updated);
      setSaved(true);
    } catch (failure) {
      setError({ message: messageFor(failure), stale: failure instanceof ApiError && failure.status === 409 });
    } finally {
      setSaving(false);
    }
  }

  return (
    <>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0 break-words">
          <h2 className="text-xl font-extrabold text-charcoal-900">{application.role}</h2>
          <p className="text-sm text-charcoal-700">{application.company}</p>
        </div>
        <StageBadge stage={application.stage} />
      </div>
      {(application.deadline || application.posting_url) && (
        <div className="flex flex-wrap gap-3 text-sm">
          {application.deadline && <p>Deadline {formatDeadline(application.deadline)}</p>}
          {application.posting_url && <a className="font-semibold text-steel-700 underline" href={application.posting_url} target="_blank" rel="noreferrer">View posting</a>}
        </div>
      )}
      <details className="preferences93"><summary>Update application</summary><Panel>
        <PanelBody>
          <form onSubmit={submit} onChange={() => setSaved(false)} className="space-y-4">
            <ApplicationFields key={application.updated_at} application={application} disabled={saving || loading} />
            {error && <RequestError message={error.message} retry={error.stale ? reload : undefined} />}
            {saved && <p role="status" className="text-sm text-emerald-800">Application saved.</p>}
            <Button type="submit" disabled={saving || loading || error?.stale}>{saving ? 'Saving…' : 'Save update'}</Button>
          </form>
        </PanelBody>
      </Panel></details>
      <Panel>
        <PanelHeader title="Application history" />
        <PanelBody>
          <details open={false}><summary className="font-semibold text-sm">View {application.history.length} activity events</summary><ol className="space-y-4 text-sm mt-3">
            {application.history.map(item => (
              <li key={item.id} className="border-l-2 border-steel-300 pl-3">
                <p className="font-semibold">{item.stage}</p>
                <time dateTime={item.created_at} className="text-xs text-charcoal-600">{new Date(item.created_at).toLocaleString()}</time>
                {item.note && <p className="whitespace-pre-wrap break-words text-charcoal-800">{item.note}</p>}
              </li>
            ))}
          </ol></details>
        </PanelBody>
      </Panel>
      <Link className="underline text-sm" to={"/app/interview-prep?application="+application.id}>Prepare for interview</Link>
      <Link className="underline text-sm" to={"/app/copilot?scope=application&application="+application.id}>Ask Copilot about application</Link>
      <ApplicationWorkspace id={application.id} onChanged={reload}/>
    </>
  );
}
