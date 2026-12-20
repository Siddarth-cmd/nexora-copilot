import {useCallback,useState,type FormEvent} from 'react';
import {Link,useSearchParams} from 'react-router-dom';
import {Button,Panel,PanelBody,PanelHeader} from '../../components/common/UIComponents';
import {apiFetch} from '../../lib/api';
import {createProposal,getGoals,getGaps,getHistory,getRoadmaps,listProposals,options,patchActivity,patchPlan,roadmapPreview,saveGoals,type Activity,type Resource,type Goal,type Plan,type Proposal} from '../../lib/copilot';
import { useResource } from '../workspace/useResource';
import {Field,inputClass,RequestError,TimezoneSelect} from '../workspace/WorkspaceUI';
import {formText,messageFor} from '../workspace/forms';
import {eventInput} from '../workspace/calendarInput';
import {ProposalCard} from '../assistant/ProposalCard';

type Job={id:string;archived:boolean;job:{title:string;company:string}};
const loadJobs=(signal:AbortSignal)=>apiFetch<Job[]>('/api/v1/jobs',{signal});
const split=(value:string)=>value.split(',').map(s=>s.trim()).filter(Boolean);

function GoalForm({initial,roles,onSave}:{initial:Goal;roles:string[];onSave:(goal:Goal)=>void}) {
 const [roleText,setRoleText]=useState(initial.roles.join(', '));
 const [error,setError]=useState('');
 const [busy,setBusy]=useState(false);
 async function submit(e:FormEvent<HTMLFormElement>){
  e.preventDefault();const f=new FormData(e.currentTarget);setBusy(true);setError('');
  try{const goal=await saveGoals({revision:initial.revision,roles:split(roleText),primary:formText(f,'primary')||null,experience:formText(f,'experience'),weekly_hours:Number(formText(f,'hours')),target_date:formText(f,'target')||null,interview_deadline:formText(f,'interview')||null,technologies:split(formText(f,'technologies')),priorities:split(formText(f,'priorities')),resource_types:split(formText(f,'resources')),budget:formText(f,'budget')});onSave(goal);}
  catch(e){setError(messageFor(e));}finally{setBusy(false);}
 }
 return <form onSubmit={submit} className="grid gap-3 sm:grid-cols-2 planForm">
  <h3 className="sm:col-span-2">What are you working toward?</h3>
  <div className="sm:col-span-2"><Field label="Target roles (comma separated)"><input value={roleText} onChange={e=>setRoleText(e.target.value)} className={inputClass} list="role-options"/></Field><datalist id="role-options">{roles.map(r=><option key={r} value={r}/>)}</datalist><div className="flex flex-wrap gap-1 mt-2">{roles.map(r=><button type="button" key={r} className="border rounded text-xs px-2 py-1" onClick={()=>setRoleText(v=>[...new Set([...split(v),r])].join(', '))}>{r}</button>)}</div></div>
  <Field label="Primary role"><input name="primary" defaultValue={initial.primary??''} className={inputClass} list="role-options"/></Field>
  <Field label="Experience level"><select name="experience" defaultValue={initial.experience} className={inputClass}>{['fresher','internship','intermediate','advanced'].map(s=><option key={s}>{s}</option>)}</select></Field>
  <h3 className="sm:col-span-2">Study schedule</h3>
  <Field label="Weekly study hours"><input name="hours" type="number" min={1} max={40} defaultValue={initial.weekly_hours} className={inputClass}/></Field>
  <Field label="Target completion date"><input name="target" type="date" defaultValue={initial.target_date??''} className={inputClass}/></Field>
  <Field label="Interview deadline"><input name="interview" type="date" defaultValue={initial.interview_deadline??''} className={inputClass}/></Field>
  <details className="sm:col-span-2 preferences93"><summary>Learning priorities, technologies & budget</summary><div className="grid sm:grid-cols-2 gap-3">
  <Field label="Preferred technologies"><input name="technologies" defaultValue={initial.technologies.join(', ')} className={inputClass}/></Field>
  <Field label="Learning priorities"><input name="priorities" defaultValue={initial.priorities.join(', ')} className={inputClass}/></Field>
  <Field label="Preferred resource types"><input name="resources" defaultValue={initial.resource_types.join(', ')} className={inputClass}/></Field>
  <Field label="Budget preference"><select name="budget" defaultValue={initial.budget} className={inputClass}><option>free-first</option><option>flexible</option></select></Field>
  </div></details>
  {error&&<RequestError message={error}/>}<Button type="submit" disabled={busy}>Save career goals</Button>
 </form>;
}
function ActivityCard({activity:a,plan,resources,onUpdate,onProposal}:{activity:Activity;plan:Plan;resources:Resource[];onUpdate:(p:Plan)=>void;onProposal:(p:Proposal)=>void}){
 const [error,setError]=useState('');
 const [busy,setBusy]=useState(false);
 async function update(e:FormEvent<HTMLFormElement>){
  e.preventDefault();setBusy(true);setError('');const f=new FormData(e.currentTarget);
  try{onUpdate(await patchActivity(plan,a.id,{status:formText(f,'status'),notes:formText(f,'notes'),hours:Number(formText(f,'hours')),week:Number(formText(f,'week')),reason:formText(f,'reason')||undefined,evidence_id:formText(f,'evidence')||undefined}));}
  catch(failure){setError(messageFor(failure));}finally{setBusy(false);}
 }
 async function request(kind:string,extra:Record<string,unknown>){
  setBusy(true);setError('');
  try{onProposal(await createProposal({kind,context:{scope:'roadmap',roadmap_id:plan.id,job_id:plan.context.job_id},...extra}));}
  catch(e){setError(messageFor(e));}finally{setBusy(false);}
 }
 return <div className="border rounded-lg p-3 space-y-2">
  <div className="flex flex-wrap justify-between gap-2 text-sm"><b>{a.topic}</b><span>{a.phase} · priority {a.priority} · week {a.week} · {a.hours} h estimated · {a.status}</span></div>
  <p className="text-sm">{a.objective}</p><p className="text-xs">{a.reason}</p><p className="text-sm">{a.practice}</p><p className="text-xs">Expected outcome: {a.outcome}</p>
  {resources.filter(r=>a.resource_ids?.includes(r.id)||(!a.resource_ids&&r.topic.toLowerCase()===a.topic.toLowerCase())).map(r=><p key={r.id} className="text-sm"><a className="underline" href={r.url} target="_blank" rel="noreferrer">{r.title}</a> · {r.source} · {r.cost}</p>)}
  {a.prerequisites.length>0&&<p className="text-xs">Prerequisites: {a.prerequisites.map(id=>plan.activities.find(t=>t.id===id)?.topic??id).join(', ')}</p>}
  {a.project&&<details><summary>Project recommendation</summary><p>Skills: {a.project.skills.join(', ')}</p><p>Suggested stack: {a.project.stack.join(', ')}</p><p>Core requirements: {a.project.requirements.join(', ')}</p><p>Validation: {a.project.validation}</p></details>}
  {error&&<RequestError message={error}/>}
  {a.status!=='archived'&&plan.status!=='archived'&&<details><summary>Edit activity</summary><form className="grid sm:grid-cols-2 gap-2 mt-2" onSubmit={update}>
   <Field label="Activity status"><select name="status" defaultValue={a.status} className={inputClass}>{['not_started','in_progress','completed','skipped','blocked'].map(s=><option key={s}>{s}</option>)}</select></Field>
   <Field label="Estimated hours"><input name="hours" type="number" min={1} max={40} defaultValue={a.hours} className={inputClass}/></Field>
   <Field label="Study week"><input name="week" type="number" min={1} max={520} defaultValue={a.week} className={inputClass}/></Field>
   <Field label="Skip or block reason"><input name="reason" defaultValue={a.skip_reason??''} className={inputClass}/></Field>
   <Field label="Learning notes"><textarea name="notes" defaultValue={a.notes} className={inputClass}/></Field>
   <Field label="Confirmed evidence ID (optional)"><input name="evidence" defaultValue={a.evidence?.id??''} className={inputClass}/></Field>
   <Button type="submit" disabled={busy}>Save activity</Button>
  </form></details>}
  {a.status!=='archived'&&<div className="space-y-2">
   <Button type="button" variant="outline" disabled={busy} onClick={()=>void request('targeted_practice',{topic:a.topic})}>Preview targeted interview</Button>
   <details><summary>Schedule study</summary><form className="grid sm:grid-cols-2 gap-2 mt-2" onSubmit={e=>{e.preventDefault();const f=new FormData(e.currentTarget);void request('schedule_study',{topic:a.id,time:eventInput(f).start,timezone:formText(f,'timezone')});}}>
    <Field label="Study date"><input name="date" type="date" required className={inputClass}/></Field><Field label="Study time"><input name="time" type="time" required className={inputClass}/></Field><Field label="Timezone"><TimezoneSelect/></Field><Button type="submit" disabled={busy}>Preview study session</Button>
   </form></details>
  </div>}
 </div>;
}
export function SkillRoadmapPage(){
 const [params]=useSearchParams();
 const goals=useResource(getGoals), catalogue=useResource(options), plans=useResource(getRoadmaps), jobs=useResource(loadJobs), proposals=useResource(listProposals);
 const [goal,setGoal]=useState<Goal>();
 const [selected,setSelected]=useState(params.get('plan')??'');
 const [jobId,setJobId]=useState(params.get('job')??'');
 const [assist,setAssist]=useState(false);
 const [priority,setPriority]=useState('');
 const [latest,setLatest]=useState<Plan>();
 const [pending,setPending]=useState<Proposal>();
 const [error,setError]=useState('');
 const [busy,setBusy]=useState(false);
 const plan=latest&&(!selected||latest.id===selected)?latest:plans.data?.find(p=>p.id===selected)||plans.data?.find(p=>p.status==='active');
 const gapsLoad=useCallback((signal:AbortSignal)=>getGaps(jobId,signal),[jobId]);
 const gaps=useResource(gapsLoad);
 const historyLoad=useCallback((signal:AbortSignal)=>plan?getHistory(plan.id,signal):Promise.resolve([]),[plan]);
 const history=useResource(historyLoad);
 async function preview(revise:boolean){setBusy(true);setError('');try{setPending(await roadmapPreview({roadmap_id:revise?plan?.id:undefined,job_id:jobId||plan?.context.job_id||undefined,assist}));}catch(e){setError(messageFor(e));}finally{setBusy(false);}}
 function changed(p:Proposal){setPending(p);if(p.status==='executed'){setLatest(undefined);plans.reload();history.reload();proposals.reload();if(p.result?.id&&p.result.path?.includes('/roadmap?plan='))setSelected(p.result.id);}}
 async function status(value:string){if(!plan)return;try{setLatest(await patchPlan(plan,{status:value}));plans.reload();}catch(e){setError(messageFor(e));}}
 const active=plan?.activities.filter(a=>a.status!=='archived')??[];
 const completed=active.filter(a=>a.status==='completed').length;
 return <div className="desk journey space-y-4"><h2 className="text-2xl font-extrabold">Career Roadmap Centre</h2><p className="text-sm text-charcoal-600">Set learning goals, review evidence gaps and plan practical preparation.</p>
  {error&&<RequestError message={error}/>}
  {(plans.loading||goals.loading)&&<p role="status">Loading goals and activities…</p>}
  {plans.error&&<RequestError message={messageFor(plans.error)} retry={plans.reload}/>}
  {goals.error&&<RequestError message={messageFor(goals.error)} retry={goals.reload}/>}
  <div className="goal93"><div><small>LEARNING GOAL</small><h3>{(goal??goals.data)?.primary||'Choose a target role'}</h3></div>
  {plan&&<div>{completed} of {active.length} activities complete<progress aria-label="Activities completed" value={completed} max={active.length||1}/></div>}</div>
  <details open={!plan}><summary>Career goals</summary><Panel><PanelBody>{(goal??goals.data)&&<GoalForm key={(goal??goals.data)!.revision} initial={(goal??goals.data)!} roles={catalogue.data?.roles??[]} onSave={g=>{setGoal(g);gaps.reload();}}/>}</PanelBody></Panel></details>
  <details open={!plan}><summary>Skill gaps and reviewed opportunity</summary><Panel><PanelBody className="space-y-2">
   <Field label="Target opportunity"><select value={jobId} onChange={e=>setJobId(e.target.value)} className={inputClass}><option value="">Career goals only</option>{jobs.data?.filter(j=>!j.archived).map(j=><option value={j.id} key={j.id}>{j.job.title} · {j.job.company}</option>)}</select></Field>
   {gaps.error&&<RequestError message={messageFor(gaps.error)} retry={gaps.reload}/>}
   {gaps.data?.gaps.length===0&&<p className="text-sm">No gaps are recorded for the selected scope.</p>}
   {gaps.data?.gaps.map((g,i)=><div key={i} className="border-b py-2 text-sm"><b>{g.topic}</b> · {g.category}<p>{g.reason}</p></div>)}
   <label className="block text-sm"><input type="checkbox" checked={assist} onChange={e=>setAssist(e.target.checked)}/> Use consented AI to prioritize a verified learning focus</label>
   <div className="flex flex-wrap gap-2"><Button disabled={busy||!goals.data||!plans.data} onClick={()=>void preview(false)}>Generate roadmap preview</Button>{plan&&<Button disabled={busy} variant="outline" onClick={()=>void preview(true)}>Preview roadmap revision</Button>}</div>
  </PanelBody></Panel></details>
  {pending&&<ProposalCard key={pending.id+pending.status} initial={pending} onChange={changed}/>}
  <Panel><PanelHeader title="Your roadmaps"/><PanelBody className="space-y-3">
   {plans.data?.length===0&&<p>No learning roadmaps yet.</p>}
   <select aria-label="Select roadmap" className={inputClass} value={plan?.id??''} onChange={e=>{setSelected(e.target.value);setLatest(undefined);}}><option value="">Choose roadmap</option>{plans.data?.map(p=><option key={p.id} value={p.id}>{p.title} · {p.status}</option>)}</select>
   {plan&&<><p className="font-bold">{plan.title} · {plan.status} · revision {plan.revision}</p><p>{completed}/{active.length} activities completed · {active.filter(a=>!['completed','skipped'].includes(a.status)).reduce((n,a)=>n+a.hours,0)} estimated hours remaining</p>
    <progress className="w-full" value={completed} max={active.length||1}/>
    <div className="flex gap-2 flex-wrap">{['active','paused','archived'].filter(s=>s!==plan.status).map(s=><Button key={s} variant="outline" onClick={()=>void status(s)}>{s==='active'?'Activate':s==='paused'?'Pause':'Archive'} roadmap</Button>)}</div>
    <Field label="Priority filter"><select className={inputClass} value={priority} onChange={e=>setPriority(e.target.value)}><option value="">All priorities</option>{[1,2,3].map(n=><option key={n} value={n}>{n}</option>)}</select></Field>
    <div className="milestones93 space-y-3">{plan.activities.filter(a=>!priority||String(a.priority)===priority).map(a=><ActivityCard key={a.id+plan.revision} activity={a} plan={plan} resources={catalogue.data?.resources??[]} onUpdate={p=>{setLatest(p);plans.reload();history.reload();}} onProposal={setPending}/>)}</div>
    <form className="space-y-2" onSubmit={e=>{e.preventDefault();const f=new FormData(e.currentTarget);void createProposal({kind:'add_activity',context:{scope:'roadmap',roadmap_id:plan.id},topic:formText(f,'topic'),hours:Number(formText(f,'hours'))}).then(setPending).catch(e=>setError(messageFor(e)));}}>
     <Field label="Add learning topic"><input name="topic" required className={inputClass}/></Field><Field label="Effort (hours)"><input type="number" name="hours" min={1} max={40} defaultValue={2} className={inputClass}/></Field><Button type="submit">Preview custom activity</Button>
    </form>
    <details><summary>Roadmap revision history</summary>{history.data?.map(h=><details key={h.revision} className="p-2"><summary>Revision {h.revision} · {new Date(h.created_at).toLocaleString()}</summary><pre className="text-xs whitespace-pre-wrap break-all">{JSON.stringify(h.snapshot,null,2)}</pre></details>)}</details>
   </>}
  </PanelBody></Panel>
  <Panel><PanelHeader title="Learning resources"/><PanelBody className="space-y-2">{catalogue.data?.resources.map(r=><div className="border-b text-sm py-2" key={r.id}><a className="font-semibold underline" href={r.url} target="_blank" rel="noreferrer">{r.title}</a> · {r.topic} · {r.source}<p className="text-xs">{r.type} · {r.cost} · {r.verification} {r.verified_at}</p></div>)}</PanelBody></Panel>
  <Panel><PanelHeader title="Pending action previews"/><PanelBody className="space-y-2">{proposals.data?.filter(p=>p.status==='proposed'&&['create_roadmap','revise_roadmap','add_activity','schedule_study','targeted_practice'].includes(p.kind)).map(p=><ProposalCard key={p.id+p.status} initial={p} onChange={changed}/>)}</PanelBody></Panel>
  <Link to="/app/interview-prep" className="underline">Practice interview topics</Link>
 </div>;
}
