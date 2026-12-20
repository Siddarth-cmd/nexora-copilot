import {BotAvatar} from 'bot-avatars';
import {ThinkingOrb} from 'thinking-orbs';
import {useReducedMotion} from '../../lib/useReducedMotion';
import { useState, type FormEvent } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { Button, Panel, PanelBody, PanelHeader } from '../../components/common/UIComponents';
import { apiFetch } from '../../lib/api';
import { getAnalytics } from '../../lib/applicationWorkflow';
import { createInterview, getInterviewOptions, interviewAnalytics, listInterviews, type Config, type Mode } from '../../lib/interviews';
import { useResource } from '../workspace/useResource';
import {loadStudentSettings} from '../../lib/studentSettings';
import { Field, inputClass, RequestError } from '../workspace/WorkspaceUI';
import { formText, messageFor } from '../workspace/forms';

type Opportunity = { id:string;archived:boolean;job:{title:string;company:string} };
const loadJobs=(signal:AbortSignal)=>apiFetch<Opportunity[]>('/api/v1/jobs',{signal});

export function InterviewPrepPage() {
  const [params]=useSearchParams();
  const reduced=useReducedMotion();
  const [configure,setConfigure]=useState(params.toString().length>0);
  const navigate=useNavigate();
  const settings=useResource(loadStudentSettings);
  const options=useResource(getInterviewOptions);
  const sessions=useResource(listInterviews);
  const analytics=useResource(interviewAnalytics);
  const jobs=useResource(loadJobs);
  const applications=useResource(getAnalytics);
  const [mode,setMode]=useState<Mode>((params.get('mode') as Mode)??(params.has('topic')?'weakness':params.has('job')||params.has('application')?'job':'general'));
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const [requestId,setRequestId]=useState(()=>crypto.randomUUID());
  const [topicText,setTopicText]=useState(params.get('topic')??'');
  const [jobId,setJobId]=useState(params.get('job')??'');
  const [applicationId,setApplicationId]=useState(params.get('application')??'');
  async function create(e:FormEvent<HTMLFormElement>) {
    e.preventDefault();const data=new FormData(e.currentTarget);setBusy(true);setError('');
    const config:Config={
      mode,role:formText(data,'role'),experience:formText(data,'experience'),difficulty:formText(data,'difficulty'),
      topics:topicText.split(',').map(x=>x.trim()).filter(Boolean),minutes:Number(formText(data,'minutes')),
      questions:Number(formText(data,'questions')),feedback:formText(data,'feedback') as Config['feedback'],assist:data.has('assist'),
      job_id:formText(data,'job')||undefined,application_id:formText(data,'application')||undefined,event_id:params.get('event')||undefined,retry_session_id:params.get('retrySession')||undefined,retry_question_id:params.get('retryQuestion')||undefined,
    };
    try{const session=await createInterview(config,requestId);navigate('/app/interview-prep/'+session.id);setRequestId(crypto.randomUUID());}
    catch(f){setError(messageFor(f));}finally{setBusy(false);}
  }
  return <div className="desk practice space-y-5">
    <header><div className="float-right"><BotAvatar type="droid" size={42} paused={!!reduced} state={busy?'working':'default'} aria-hidden="true"/></div><h2 className="text-2xl font-extrabold text-charcoal-900">Interview Preparation Centre</h2><p className="text-sm text-charcoal-600 mt-1">Practice with adaptive questions, review evidence and track your preparation.</p>{params.has("retryQuestion")&&<p className="text-sm">Retrying an exact previous question with current evidence checks.</p>}</header>
    {error&&<RequestError message={error}/>}
    {options.loading&&<p role="status">Loading practice modes…</p>}
    {options.error&&<RequestError message={messageFor(options.error)} retry={options.reload}/>}
    <Panel><PanelHeader title="Start new interview"/><PanelBody>
      <p className="text-sm mb-3">Choose a practice format to set up your session.</p>
      <div className="modes93">{options.data&&Object.entries(options.data.modes).map(([key,label],i)=><button type="button" aria-expanded={configure&&mode===key} key={key} onClick={()=>{setMode(key as Mode);setConfigure(true);requestAnimationFrame(()=>document.querySelector<HTMLSelectElement>('.practice form select')?.focus())}}><small>{String(i+1).padStart(2,'0')}</small>{label}<span>↘</span></button>)}</div>
      <div hidden={!configure}>
      <button className="my-3 underline text-sm" onClick={()=>setConfigure(false)}>Hide setup</button>
      <form onSubmit={create} className="grid gap-4 sm:grid-cols-2 planForm">
        <h3 className="sm:col-span-2">Role &amp; practice focus</h3>
        <Field label="Interview mode"><select className={inputClass} value={mode} onChange={e=>setMode(e.target.value as Mode)}>{options.data&&Object.entries(options.data.modes).map(([key,label])=><option value={key} key={key}>{label}</option>)}</select></Field>
        <Field label="Target role"><input name="role" className={inputClass} maxLength={120} placeholder="Software engineer"/></Field>
        <Field label="Experience level"><select name="experience" className={inputClass}><option>fresher</option><option>internship</option><option>early career</option><option>experienced</option></select></Field>
        <Field label="Difficulty"><select name="difficulty" key={settings.data?.interview_difficulty??"loading"} defaultValue={settings.data?.interview_difficulty??"intermediate"} className={inputClass}><option>beginner</option><option>intermediate</option><option>advanced</option></select></Field>
        <div className="sm:col-span-2"><Field label="Topics (optional, comma separated)"><input className={inputClass} value={topicText} onChange={e=>setTopicText(e.target.value)} list="interview-topics" placeholder="Python, REST APIs, SQL"/></Field><datalist id="interview-topics">{options.data?.topics.map(t=><option key={t} value={t}/>)}</datalist><div className="flex flex-wrap gap-2 mt-2">{['Python','SQL','REST APIs','Data structures and algorithms','Teamwork'].map(t=><button key={t} type="button" className="text-xs border rounded px-2 py-1" onClick={()=>setTopicText(v=>[v,t].filter(Boolean).join(', '))}>{t}</button>)}</div></div>
        <h3 className="sm:col-span-2">Timing &amp; feedback</h3>
        <Field label="Duration (minutes)"><input name="minutes" type="number" min={1} max={120} defaultValue={20} className={inputClass}/></Field>
        <Field label="Number of questions"><input name="questions" type="number" min={1} max={30} defaultValue={5} className={inputClass}/></Field>
        <Field label="Feedback mode"><select name="feedback" key={settings.data?.interview_feedback??"loading"} defaultValue={settings.data?.interview_feedback??"practice"} className={inputClass}><option value="practice">Practice · immediate feedback</option><option value="simulation">Simulation · feedback after completion</option></select></Field>
        <details className="sm:col-span-2 preferences93" open={Boolean(jobId||applicationId)}><summary>Link a job or application</summary><div className="grid gap-3 sm:grid-cols-2"><Field label="Opportunity"><select name="job" value={jobId} onChange={e=>setJobId(e.target.value)} className={inputClass}><option value="">No opportunity</option>{jobs.data?.filter(j=>!j.archived).map(j=><option value={j.id} key={j.id}>{j.job.title} · {j.job.company}</option>)}</select></Field>
        <Field label="Tracked application"><select name="application" value={applicationId} onChange={e=>setApplicationId(e.target.value)} className={inputClass}><option value="">No application</option>{applications.data?.applications.filter(a=>!a.archived).map(a=><option value={a.id} key={a.id}>{a.role} · {a.company}</option>)}</select></Field>
        </div></details>{params.has('event')&&<p className="text-sm">Linked employer interview selected from Career Calendar.</p>}
        <label className="sm:col-span-2 block text-sm"><input name="assist" type="checkbox"/> Use consented external AI for question wording and technical answer review. Review uses redacted answer text.</label>
        <Button disabled={busy||!options.data} type="submit">{busy&&<ThinkingOrb size={20} state="working" paused={!!reduced} aria-hidden="true"/>}{busy?'Creating…':'Create interview'}</Button>
      </form></div>
    </PanelBody></Panel>
    <Panel><PanelHeader title="Interview history"/><PanelBody className="space-y-2">
      {sessions.error&&<RequestError message={messageFor(sessions.error)} retry={sessions.reload}/>}
      {sessions.data?.length===0&&<p>No interview sessions yet. Start a practice session above.</p>}
      {sessions.data?.map(s=><Link className="block border rounded-lg p-3 hover:bg-canvas-50" key={s.id} to={'/app/interview-prep/'+s.id}><b>{options.data?.modes[s.config.mode]??s.config.mode}</b> · {s.config.role||'General preparation'}<p className="text-sm">{s.status.replace('_',' ')} · {new Date(s.updated_at).toLocaleString()} {s.report?.average!=null&&'· Concept coverage '+s.report.average+'%'}</p><p className="text-xs underline">{s.status==='completed'||s.status==='abandoned'?'Review report':'Resume session'}</p></Link>)}
    </PanelBody></Panel>
    <Panel><PanelHeader title="Performance analytics"/><PanelBody className="space-y-3">
      {analytics.error&&<RequestError message={messageFor(analytics.error)} retry={analytics.reload}/>}
      {analytics.data&&<><div className="grid grid-cols-2 sm:grid-cols-4 gap-2">{[['Sessions',analytics.data.count],['Completed',analytics.data.completed],['Incomplete',analytics.data.incomplete],['Last 7 days',analytics.data.practice_last_7_days],['Mean concept coverage',analytics.data.average??'No scores']].map(([label,value])=><div className="border rounded p-3" key={label}><p className="text-xs">{label}</p><b className="text-lg">{value}</b></div>)}</div>
        <p className="text-xs text-charcoal-600">Scores summarize assessed technical concept coverage. Other answer types use structured review.</p>
        {Object.entries(analytics.data.topics).map(([topic,value])=><div className="flex flex-wrap justify-between gap-2 border-b py-2" key={topic}><span>{topic} · {value.attempts} attempts · {value.average??'Manual review'}</span><Link className="underline" to={'/app/interview-prep?mode=weakness&topic='+encodeURIComponent(topic)} onClick={()=>{setMode('weakness');setTopicText(topic);}}>Practice topic</Link></div>)}
        <p className="text-sm">Difficulty distribution: {Object.entries(analytics.data.difficulty).map(([k,v])=>k+" "+v).join(" · ")||"No completed sessions"}</p><p className="text-sm">Completed by mode: {Object.entries(analytics.data.modes).map(([k,v])=>(options.data?.modes[k as Mode]??k)+" "+v).join(" · ")||"No completed sessions"}</p>
        {analytics.data.recent_scores.length>1&&<p>Recent comparable session scores: {analytics.data.recent_scores.join(' → ')} · {analytics.data.trend?.replaceAll("_"," ")}</p>}{Object.entries(analytics.data.mode_performance??{}).map(([key,value])=><p className="text-sm" key={key}>{options.data?.modes[key as Mode]??key}: {value.completed} completed, {value.average??"No comparable technical scores"}{value.average!==null?"% mean coverage":""}</p>)}
        {Object.entries(analytics.data.misconceptions).map(([m,n])=><p key={m} className="text-sm">Recurring concept to correct: {m} ({n})</p>)}
        {analytics.data.recommendations.length>0&&<><h3 className="font-bold">Recommended practice</h3>{analytics.data.recommendations.map((r,i)=><button key={r.topic+i} type="button" className="block underline" onClick={()=>{setMode('weakness');setConfigure(true);setTopicText(r.topic);window.scrollTo({top:0,behavior:'smooth'});}}>Practice {r.topic}: {r.concepts.join(', ')}</button>)}</>}
      </>}
    </PanelBody></Panel>
  </div>;
}
