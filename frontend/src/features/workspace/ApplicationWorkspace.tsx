import {loadStudentSettings} from "../../lib/studentSettings";
import { useCallback, useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { Button, Panel, PanelBody, PanelHeader } from '../../components/common/UIComponents';
import { command, downloadFile, getApplicationWorkspace, getLibrary, type ApplicationWorkspace as View, type CalendarEvent, type Followup } from '../../lib/applicationWorkflow';
import { useResource } from './useResource';
import { Field, inputClass, RequestError } from './WorkspaceUI';
import { formText, messageFor } from './forms';
import { eventInput } from './calendarInput';

const today = () => new Date().toLocaleDateString('en-CA');
const uid = () => crypto.randomUUID();
const kinds = ['status inquiry','recruiter introduction','post-interview thank-you','requested documents','offer clarification','interview confirmation','custom'];
const eventKinds = ['Custom','Assessment','Technical interview','HR interview','Recruiter call','Group discussion','Interview','Offer deadline','Mock interview','Study session'];
export function EventFields({event, interview=false}:{event?:CalendarEvent;interview?:boolean}) {
  const settings=useResource(loadStudentSettings);
  const timezone=event?.timezone??settings.data?.timezone??"Asia/Kolkata";
  return <div className="grid gap-3 sm:grid-cols-2">
    <Field label="Round or event name"><input name="title" className={inputClass} defaultValue={event?.title} required maxLength={200}/></Field>
    <Field label="Event type"><select name="kind" className={inputClass} defaultValue={event?.kind ?? (interview?'Technical interview':'Custom')}>{eventKinds.filter(k=>!interview||!['Custom','Mock interview','Study session'].includes(k)).map(k=><option key={k}>{k}</option>)}</select></Field>
    <Field label="Date"><input name="date" type="date" className={inputClass} defaultValue={event?.start.slice(0,10)??today()} required/></Field>
    <Field label="Time (leave blank for all-day)"><input name="time" type="time" className={inputClass} defaultValue={event?.all_day?'':event?.start.slice(11,16)??'10:00'}/></Field>
    <Field label="Timezone"><select name="timezone" className={inputClass} key={timezone} defaultValue={timezone}>{Array.from(new Set(['Asia/Kolkata','UTC',Intl.DateTimeFormat().resolvedOptions().timeZone,timezone])).map(t=><option key={t}>{t}</option>)}</select></Field>
    <Field label="Duration in minutes"><input name="duration" type="number" min={1} max={1440} defaultValue={event?.duration??60} className={inputClass}/></Field>
    <Field label="Mode"><input name="mode" defaultValue={event?.mode} className={inputClass}/></Field>
    <Field label="Meeting URL"><input name="meeting_url" type="url" defaultValue={event?.meeting_url??''} className={inputClass}/></Field>
    <Field label="Location"><input name="location" defaultValue={event?.location} className={inputClass}/></Field>
    <Field label="Interviewer (optional)"><input name="interviewer" defaultValue={event?.interviewer} className={inputClass}/></Field>
    <Field label="Preparation notes"><textarea name="notes" defaultValue={event?.notes} className={inputClass}/></Field>
    <Field label="Outcome notes"><textarea name="outcome" defaultValue={event?.outcome} className={inputClass}/></Field>
    <Field label="Status"><select name="status" defaultValue={event?.status??'scheduled'} className={inputClass}><option>scheduled</option><option>completed</option><option>cancelled</option></select></Field>
  </div>;
}
function EventEditor({event,save,busy}:{event?:CalendarEvent;save:(value:Record<string,unknown>)=>void;busy:boolean}) {
  return <form className="space-y-3 border rounded-lg p-3" onSubmit={e=>{e.preventDefault();save(eventInput(new FormData(e.currentTarget)));}}>
    <EventFields event={event} interview/><Button disabled={busy} type="submit">{event?'Save interview':'Schedule interview'}</Button>
  </form>;
}
function FollowupEditor({task,save,draft,busy}:{task?:Followup;save:(values:Record<string,unknown>)=>void;draft:(action:string,values?:Record<string,unknown>)=>void;busy:boolean}) {
  const [copyStatus,setCopyStatus]=useState('');
  return <div className="border rounded-lg p-3 space-y-3">
    <form className="grid gap-2 sm:grid-cols-2" onSubmit={e=>{e.preventDefault();const f=new FormData(e.currentTarget);save({kind:formText(f,'kind'),due:formText(f,'due'),status:formText(f,'status'),notes:formText(f,'notes')});}}>
      <Field label="Follow-up type"><select name="kind" defaultValue={task?.kind??kinds[0]} className={inputClass}>{kinds.map(k=><option key={k}>{k}</option>)}</select></Field>
      <Field label="Your reminder date"><input name="due" type="date" defaultValue={task?.due??today()} required className={inputClass}/></Field>
      <Field label="Status"><select name="status" defaultValue={task?.status??'pending'} className={inputClass}>{['pending','completed','cancelled','archived'].map(s=><option key={s}>{s}</option>)}</select></Field>
      <Field label="Private notes"><input name="notes" defaultValue={task?.notes} className={inputClass}/></Field>
      <Button type="submit" disabled={busy}>{task?'Save / snooze follow-up':'Create follow-up'}</Button>
    </form>
    {task&&<><div className="flex flex-wrap gap-2"><Button disabled={busy} onClick={()=>draft('generate')}>Generate template</Button><Button disabled={busy} onClick={()=>draft('generate',{assist:true})}>Generate with consented AI</Button></div>
      {task.execution&&<p className="text-sm">{task.execution.actual} {task.execution.reason}</p>}
      <form onSubmit={e=>{e.preventDefault();draft('save',{text:formText(new FormData(e.currentTarget),'draft')});}} className="space-y-2">
        <Field label="Message draft"><textarea name="draft" aria-label="Message draft" rows={6} className={inputClass} defaultValue={task.draft} maxLength={4000}/></Field>
        <div className="flex flex-wrap gap-2"><Button disabled={busy} type="submit">Save draft</Button><Button type="button" disabled={!task.draft} onClick={()=>{void navigator.clipboard.writeText(task.draft??'').then(()=>setCopyStatus('Copied.')).catch(()=>setCopyStatus('Clipboard unavailable. Select and copy the text.'));}}>Copy saved draft</Button><Button type="button" disabled={busy||!task.draft} onClick={()=>draft('sent')}>Record manually sent</Button></div>
      </form><p role="status" className="text-sm">{copyStatus} {task.sent_at?'Manually sent recorded: '+new Date(task.sent_at).toLocaleString():''}</p></>}
  </div>;
}
export function ApplicationWorkspace({id,onChanged}:{id:string;onChanged:()=>void}) {
  const loader=useCallback((signal:AbortSignal)=>getApplicationWorkspace(id,signal),[id]);
  const resource=useResource(loader);
  const library=useResource(getLibrary);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const [updated,setUpdated]=useState<View>();
  const view=updated&&updated.id===id&&(!resource.data||updated.updated_at>=resource.data.updated_at)?updated:resource.data;
  if(!view)return <p>{resource.error?messageFor(resource.error):'Loading application workspace…'}</p>;
  const data=view.workspace;
  async function save(path:string,values:Record<string,unknown>,method='PUT') {
    if(!view)return;setBusy(true);setError('');
    try{setUpdated(await command(view,path,values,method));onChanged();}
    catch(e){setError(messageFor(e));}
    finally{setBusy(false);}
  }
  function settings(e:FormEvent<HTMLFormElement>){e.preventDefault();const f=new FormData(e.currentTarget);void save('settings',{notes:formText(f,'notes'),employment:formText(f,'employment'),location:formText(f,'location'),required_resume:f.has('required_resume'),required_letter:f.has('required_letter'),offer_deadline:formText(f,'offer_deadline')||null});}
  return <div className="space-y-4">
    {error&&<RequestError message={error} retry={()=>{setUpdated(undefined);resource.reload();}}/>}
    <Panel><PanelHeader title="Application readiness"/><PanelBody className="space-y-3">
      <p className="font-bold">{view.approved?'Currently approved':view.readiness.ready?'Ready for package approval':'Review required'} · {view.readiness.eligibility}</p>
      <p>Compatibility {view.readiness.compatibility??'not calculated'}{view.readiness.compatibility!==null?'%':''}</p>
      {view.opportunity&&<Link className="underline" to={'/app/jobs/'+view.opportunity.id}>Opportunity and evidence · {view.opportunity.source}</Link>}
      <ul className="list-disc pl-5 text-sm">{view.readiness.blockers.map(b=><li key={b}>{b}</li>)}</ul>
      {view.readiness.recommendations.map(b=><p className="text-sm text-charcoal-600" key={b}>{b}</p>)}
      <div className="flex flex-wrap gap-2"><Button disabled={busy||!view.readiness.ready||view.approved} onClick={()=>void save('approve',{fingerprint:view.readiness.fingerprint},'POST')}>Approve exact package</Button><Button disabled={busy||!data.approval} onClick={()=>void save('revoke',{},'POST')}>Revoke approval</Button></div>
      <details><summary>Review matching and requirement evidence</summary><pre className="text-xs whitespace-pre-wrap break-all">{JSON.stringify({match:view.readiness.package.match,requirements:view.readiness.package.requirements},null,2)}</pre></details>
    </PanelBody></Panel>
    <Panel><PanelHeader title="Package checklist"/><PanelBody className="space-y-3">
      {view.readiness.package.checklist.map(item=><label className="flex items-center gap-2 text-sm" key={item.id}><input type="checkbox" checked={item.done} disabled={busy||item.system} onChange={e=>void save('checklist/'+item.id,{label:item.label,done:e.target.checked,required:item.required})}/>{item.label} {item.system?'· system verified':item.required?'· required':'· optional'}</label>)}
      <form className="flex flex-wrap gap-2" onSubmit={e=>{e.preventDefault();const f=new FormData(e.currentTarget);void save('checklist/'+uid(),{label:formText(f,'label'),done:false,required:f.has('required')});}}>
        <input name="label" aria-label="Custom checklist item" required maxLength={200} className={inputClass}/><label><input name="required" type="checkbox"/> Required</label><Button disabled={busy} type="submit">Add checklist item</Button>
      </form>
    </PanelBody></Panel>
    <Panel><PanelHeader title="Attached document versions"/><PanelBody className="space-y-3">
      <Link to="/app/studio" className="underline">Open Resume Studio to generate, validate or approve</Link>
      {(['resume','letter'] as const).map(kind=><div key={kind} className="border rounded p-3 space-y-2">
        <p className="font-semibold">{kind} — {view.readiness.package.documents[kind]?.title??'Unattached'} {data.attachments[kind]&&'v'+data.attachments[kind].version} {view.readiness.package.documents[kind]?.approved?'· approved':''}</p>
        <form className="flex flex-wrap gap-2" onSubmit={e=>{e.preventDefault();const id=formText(new FormData(e.currentTarget),'doc');const doc=library.data?.find(d=>d.id===id);void save('attachments/'+kind,{document_id:doc?.id??null,version:doc?.head??null});}}>
          <select name="doc" aria-label={'Attach '+kind} className={inputClass} defaultValue={data.attachments[kind]?.id??''}><option value="">Remove attachment</option>{library.data?.filter(d=>d.kind===kind&&!d.archived&&(d.job_id===view.opportunity?.id||(kind==='resume'&&!d.job_id))).map(d=><option key={d.id} value={d.id}>{d.title} v{d.head}</option>)}</select>
          <Button disabled={busy} type="submit">Save {kind} attachment</Button>
        </form>
        {data.attachments[kind]&&<><Button disabled={!view.readiness.package.documents[kind]?.approved} onClick={()=>void downloadFile('/documents/'+data.attachments[kind].id+'/export/pdf?version='+data.attachments[kind].version,kind+'.pdf').catch(e=>setError(messageFor(e)))}>Download approved PDF</Button><details><summary>Validation and exact evidence</summary><pre className="text-xs whitespace-pre-wrap break-all">{JSON.stringify(view.readiness.package.documents[kind],null,2)}</pre></details></>}
      </div>)}
    </PanelBody></Panel>
    <details className="preferences93"><summary>Submission and approval history</summary><Panel><PanelBody className="space-y-3">
      <p className="text-sm">{data.submission?'Student-recorded external submission on file.':'No submission recorded.'}</p>
      {!data.submission&&<form className="space-y-2" onSubmit={e=>{e.preventDefault();const f=new FormData(e.currentTarget);void save('submit',{confirmed:true,historical:f.has('historical'),submitted_at:new Date(formText(f,'submitted_at')).toISOString(),reference:formText(f,'reference')||null,notes:formText(f,'notes')},'POST');}}>
        <Field label="Submission date and time"><input type="datetime-local" name="submitted_at" className={inputClass} required/></Field>
        <Field label="External confirmation reference (optional)"><input name="reference" className={inputClass}/></Field>
        <Field label="Submission notes"><textarea name="notes" className={inputClass}/></Field>
        <label className="block"><input name="historical" type="checkbox"/> External or historical application without a current approved package</label>
        <label className="block"><input type="checkbox" required/> I independently submitted this application outside Nexora.</label>
        <Button disabled={busy} type="submit">Record confirmed submission</Button>
      </form>}
      {view.snapshots.map(s=><details key={s.id}><summary className="font-semibold">{s.kind} · {new Date(s.created_at).toLocaleString()}</summary><pre className="text-xs whitespace-pre-wrap break-all">{JSON.stringify(s.payload,null,2)}</pre></details>)}
    </PanelBody></Panel></details>
    <details className="preferences93"><summary>Private application settings</summary><Panel><PanelBody><form className="space-y-3" onSubmit={settings}>
      <Field label="Employment type"><input name="employment" className={inputClass} defaultValue={data.employment}/></Field>
      <Field label="Location"><input name="location" className={inputClass} defaultValue={data.location}/></Field>
      <Field label="Private notes"><textarea name="notes" className={inputClass} defaultValue={data.notes} rows={4}/></Field>
      <Field label="Offer response deadline"><input type="date" name="offer_deadline" className={inputClass} defaultValue={data.offer_deadline??''}/></Field>
      <label className="block"><input type="checkbox" name="required_resume" defaultChecked={data.required_resume}/> Resume required</label>
      <label className="block"><input type="checkbox" name="required_letter" defaultChecked={data.required_letter}/> Cover letter required</label>
      <Button disabled={busy} type="submit">Save settings</Button>
    </form><Button disabled={busy} onClick={()=>void save('archive/'+!data.archived,{},'POST')}>{data.archived?'Restore application':'Archive application'}</Button></PanelBody></Panel></details>
    <Panel><PanelHeader title="Interview rounds"/><PanelBody className="space-y-3">
      {Object.values(data.interviews).map(e=><EventEditor key={e.id+view.updated_at} event={e} busy={busy} save={v=>void save('interviews/'+e.id,{event:v})}/>)}
      <EventEditor key={'new'+Object.keys(data.interviews).length} busy={busy} save={v=>void save('interviews/'+uid(),{event:v})}/>
    </PanelBody></Panel>
    <Panel><PanelHeader title="Follow-up tasks"/><PanelBody className="space-y-3">
      {Object.values(data.followups).map(t=><FollowupEditor key={t.id+view.updated_at} task={t} busy={busy} save={v=>void save('followups/'+t.id,v)} draft={(action,v)=>void save('followups/'+t.id+'/draft',{action,...v},'POST')}/>)}
      <FollowupEditor key={'new'+Object.keys(data.followups).length} busy={busy} save={v=>void save('followups/'+uid(),v)} draft={()=>{}}/>
    </PanelBody></Panel>
  </div>;
}



