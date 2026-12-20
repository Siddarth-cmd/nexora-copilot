import { useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { Button, Panel, PanelBody, PanelHeader } from '../../components/common/UIComponents';
import { changeNotice, downloadFile, getAnalytics, getCalendar, getNotifications, saveCalendar, type CalendarEvent } from '../../lib/applicationWorkflow';
import { EventFields } from './ApplicationWorkspace';
import { eventInput, overlappingEvents } from './calendarInput';
import { useResource } from './useResource';
import {loadStudentSettings} from '../../lib/studentSettings';
import { inputClass, RequestError } from './WorkspaceUI';
import { messageFor } from './forms';

export function ApprovalCentrePage() {
  const resource=useResource(getAnalytics);
  const [queue,setQueue]=useState('All');
  const rows=resource.data?.applications.filter(a=>!a.archived&&['Preparing','Ready for review','Approved'].includes(a.stage));
  return <div className="desk reviews space-y-4"><h2 className="text-xl font-extrabold">Approval Centre</h2>
    <p className="text-sm text-charcoal-700">Review exact application packages and resolve missing requirements before approving.</p>
    {resource.error&&<RequestError message={messageFor(resource.error)} retry={resource.reload}/>}
    {resource.loading&&<p role="status">Loading packages…</p>}
    {rows?.length?<nav className="stagebar" aria-label="Package status">{['All','Preparing','Ready for review','Approved'].map(s=><button key={s} aria-pressed={queue===s} onClick={()=>setQueue(s)}>{s} <b>{rows.filter(r=>s==='All'||r.stage===s).length}</b></button>)}</nav>:null}
    <Panel><PanelBody className="space-y-3">{rows?.length===0&&<div className="next93"><small>PACKAGE REVIEW</small><h3>Your queue is clear</h3><p>No application packages to review. Move a role to Preparing in your tracker to begin assembling its documents.</p><Link to="/app/applications">Visit tracker →</Link></div>}
      {rows?.length&&!rows.some(r=>queue==='All'||r.stage===queue)?<p>No packages in this stage.</p>:null}
      {rows?.filter(a=>queue==='All'||queue===a.stage).map(a=><Link key={a.id} className="review93" to={'/app/applications/'+a.id}><span><b>{a.role}</b><br/>{a.company}</span><span>{a.stage} · {a.eligibility}<br/>Match · {a.compatibility??"No score"} · {a.approval?"Approved":a.ready?"Ready":"Needs review"}</span><strong>Review →</strong></Link>)}
    </PanelBody></Panel>
  </div>;
}
export function CalendarPage() {
  const resource=useResource(getCalendar);
  const dialog=useRef<HTMLDialogElement>(null);
  const day=(date:Date)=>[date.getFullYear(),String(date.getMonth()+1).padStart(2,'0'),String(date.getDate()).padStart(2,'0')].join('-');
  const today=day(new Date());
  const [view,setView]=useState('month');
  const [month,setMonth]=useState(today.slice(0,7));
  const [selectedDay,setSelectedDay]=useState('');
  const eventDate=(e:CalendarEvent)=>e.all_day?e.start.slice(0,10):new Intl.DateTimeFormat('sv-SE',{timeZone:e.timezone}).format(new Date(e.start));
  const [filter,setFilter]=useState('');
  const [edit,setEdit]=useState<CalendarEvent>();
  const [error,setError]=useState('');
  const [busy,setBusy]=useState(false);
  const events=resource.data?.filter(e=>!filter||e.kind===filter)??[];
  const conflicts=overlappingEvents(resource.data??[]);
  const dates=Array.from({length:new Date(Number(month.slice(0,4)),Number(month.slice(5)),0).getDate()},(_,i)=>month+'-'+String(i+1).padStart(2,'0'));
  const firstWeekday=new Date(Number(month.slice(0,4)),Number(month.slice(5))-1,1).getDay();
  async function submit(e:React.FormEvent<HTMLFormElement>){
    e.preventDefault();const form=e.currentTarget;setBusy(true);setError('');
    try{await saveCalendar(edit?.id??crypto.randomUUID(),{...eventInput(new FormData(form)),expected_updated_at:edit?.updated_at??null});setEdit(undefined);form.reset();dialog.current?.close();resource.reload();}
    catch(f){setError(messageFor(f));}
    finally{setBusy(false);}
  }
  function eventRow(event:CalendarEvent){return <div key={event.id} className="event93 text-sm space-y-1 break-words"><p className="font-bold">{event.title}</p><p>{event.kind} · {event.status}</p><p>{event.all_day?event.start+" · All day":new Intl.DateTimeFormat(undefined,{timeZone:event.timezone,dateStyle:"medium",timeStyle:"short"}).format(new Date(event.start))} {!event.all_day&&event.timezone}</p>{event.roadmap_id?<Link className="underline" to={'/app/roadmap?plan='+event.roadmap_id}>Open study roadmap</Link>:event.practice_session_id?<Link className="underline" to={'/app/interview-prep/'+event.practice_session_id}>Open practice session</Link>:event.application_id?<><Link className="underline" to={'/app/applications/'+event.application_id}>Open application</Link>{event.status==='scheduled'&&['Technical interview','HR interview','Interview','Assessment','Recruiter call','Group discussion'].includes(event.kind)&&<Link className="block underline" to={'/app/interview-prep?application='+event.application_id+'&event='+event.id}>Prepare for interview</Link>}</>:<button className="underline" onClick={()=>{setEdit(event);dialog.current?.showModal()}}>Edit event</button>}</div>;}
  return <div className="desk diary space-y-4"><h2 className="text-xl font-extrabold">Career calendar</h2>
    {(error||resource.error)&&<RequestError message={error||messageFor(resource.error)} retry={resource.reload}/>}
    <div className="flex flex-wrap gap-2"><Button disabled={resource.loading||!!resource.error} onClick={()=>{setEdit(undefined);dialog.current?.showModal()}}>Create event</Button><Button variant="outline" aria-pressed={view==='agenda'} onClick={()=>setView('agenda')}>Agenda</Button><Button variant="outline" aria-pressed={view==='month'} onClick={()=>setView('month')}>Month</Button><Button variant="outline" onClick={()=>void downloadFile('/career/calendar.ics','nexora-calendar.ics').catch(e=>setError(messageFor(e)))}>Export ICS</Button><select aria-label="Filter events" className={inputClass} value={filter} onChange={e=>setFilter(e.target.value)}><option value="">All events</option>{Array.from(new Set(resource.data?.map(e=>e.kind))).map(k=><option key={k}>{k}</option>)}</select></div>
    {conflicts.length>0&&<div role="status" className="rounded border border-amber-300 bg-amber-50 p-3 text-sm"><b>Overlapping calendar events</b>{conflicts.map(({first,second})=><p key={first.id+second.id}>{first.title} overlaps {second.title}. Review their times.</p>)}</div>}
    <Panel><PanelBody className="space-y-3">{resource.loading&&<p role="status">Loading calendar…</p>}{resource.data&&events.length===0&&<p>{filter?'No events match this filter.':'No scheduled events.'}</p>}
      {view==='agenda'?events.map(eventRow):<><div className="flex flex-wrap items-center gap-2"><button onClick={()=>{setMonth(today.slice(0,7));setSelectedDay(today)}}>Today</button>{[-1,1].map(n=><button key={n} onClick={()=>{setSelectedDay('');setMonth(day(new Date(+month.slice(0,4),+month.slice(5)-1+n,1)).slice(0,7))}}>{n<0?'← Previous':'Next →'}</button>)}<input type="month" aria-label="Calendar month" value={month} onChange={e=>{setSelectedDay('');setMonth(e.target.value||month)}} className={inputClass}/></div><div className="month93">{["Sun","Mon","Tue","Wed","Thu","Fri","Sat"].map(day=><div key={day} className="text-center text-xs font-semibold py-1">{day}</div>)}{Array.from({length:firstWeekday},(_,i)=><div key={"offset-"+i} aria-hidden="true"/>)}{dates.map(d=><div key={d} aria-current={d===today?"date":undefined} className="day93"><button type="button" aria-label={d+' · '+events.filter(e=>eventDate(e)===d).length+' events'} aria-pressed={selectedDay===d} onClick={()=>setSelectedDay(d)}><b>{d.slice(-2)}</b>{events.filter(e=>eventDate(e)===d).map(e=><span key={e.id}>{e.title}</span>)}</button></div>)}</div>
      {selectedDay.startsWith(month)&&<button className="underline" onClick={()=>setSelectedDay('')}>Show entire month</button>}
      <h3>{selectedDay.startsWith(month)?selectedDay:'This month'}</h3>
      {events.filter(e=>eventDate(e).startsWith(selectedDay.startsWith(month)?selectedDay:month)).map(eventRow)}
      {events.length>0&&!events.some(e=>eventDate(e).startsWith(selectedDay.startsWith(month)?selectedDay:month))&&<p>No events in this period.</p>}</>}
    </PanelBody></Panel>
    <dialog ref={dialog} aria-label="Calendar event" onCancel={e=>{if(busy)e.preventDefault()}} onClose={()=>{setEdit(undefined);setError('')}}>
    <button disabled={busy} onClick={()=>dialog.current?.close()}>Close</button>{error&&<p role="alert">{error}</p>}
    <Panel><PanelHeader title={edit?'Edit calendar event':'Create calendar event'}/><PanelBody>
      <form key={edit?.id??'new'} onSubmit={submit} className="space-y-3"><EventFields event={edit}/><div className="flex gap-2"><Button disabled={busy} type="submit">Save event</Button>{edit&&<Button type="button" onClick={()=>dialog.current?.close()}>Cancel edit</Button>}</div></form>
    </PanelBody></Panel></dialog>
  </div>;
}
export function CareerNotifications() {
  const settings=useResource(loadStudentSettings);
  const resource=useResource(getNotifications);
  const [error,setError]=useState('');
  if(settings.data?.show_notifications===false)return <Panel><PanelHeader title="Notifications"/><PanelBody><Link to="/app/ai">Notifications hidden in settings</Link></PanelBody></Panel>;
  return <Panel><PanelHeader title="Notifications"/><PanelBody className="space-y-2">
    {(error||resource.error)&&<RequestError message={error||messageFor(resource.error)} retry={resource.reload}/>}
    {resource.data?.filter(n=>n.status!=='dismissed').length===0&&<p className="text-sm">No current notifications.</p>}
    {resource.data?.filter(n=>n.status!=='dismissed').map(n=><div key={n.key} className="border rounded p-2 flex flex-wrap gap-2 items-center text-sm"><span className="flex-1">{n.application_id?<Link className="underline" to={'/app/applications/'+n.application_id}>{n.title}</Link>:n.title} · {n.status}</span>{[n.status==='read'?'unread':'read','dismissed'].map(status=><Button key={status} onClick={()=>void changeNotice(n,status).then(resource.reload).catch(e=>setError(messageFor(e)))}>{status==='dismissed'?'Dismiss':'Mark '+status}</Button>)}</div>)}
  </PanelBody></Panel>;
}
export function ApplicationAnalytics() {
  const resource=useResource(getAnalytics);
  return <Panel><PanelHeader title="Application analytics"/><PanelBody className="space-y-3">
    {resource.error&&<RequestError message={messageFor(resource.error)} retry={resource.reload}/>}
    {resource.data&&<><div className="grid grid-cols-2 md:grid-cols-4 gap-2">{[['Tracked',resource.data.tracked],['Pending follow-ups',resource.data.pending_followups],['Approved packages',resource.data.approved_packages],['Pending reviews',resource.data.pending_reviews],['Recorded submissions',resource.data.recorded_submissions],...Object.entries(resource.data.counts)].map(([label,count])=><div key={label} className="border p-3 rounded"><p className="text-xs">{label}</p><p className="font-bold text-xl">{count}</p></div>)}</div>
    <p className="text-sm">Counts reflect current stages of active applications.</p><Link className="underline" to="/app/calendar">View upcoming interviews and deadlines</Link></>}
  </PanelBody></Panel>;
}
