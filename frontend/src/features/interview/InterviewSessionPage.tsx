import {SplitWorkspace} from '../../components/ui/SplitWorkspace';
import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react';
import { Link, useParams } from 'react-router-dom';
import { Button, Panel, PanelBody, PanelHeader } from '../../components/common/UIComponents';
import { getInterview, interviewCommand, scheduleInterview, type Answer, type Evaluation, type Session } from '../../lib/interviews';
import { useResource } from '../workspace/useResource';
import { Field, inputClass, RequestError, TimezoneSelect } from '../workspace/WorkspaceUI';
import { messageFor, formText } from '../workspace/forms';
import { eventInput } from '../workspace/calendarInput';

function Feedback({evaluation}:{evaluation:Evaluation}) {
  return <div className="space-y-2 text-sm">
    <p className="font-semibold">{evaluation.method} · {evaluation.score===null?'Manual or unscored review':evaluation.score+'% observed concept coverage'}</p>
    {evaluation.execution&&<p>{evaluation.execution.actual} {evaluation.execution.model??''} {evaluation.execution.reason??''}</p>}
    {Object.entries(evaluation.dimensions).map(([key,value])=><p key={key}>{key}: {value}</p>)}
    {evaluation.hits.length>0&&<ul className="list-disc pl-5">{evaluation.hits.map((h,i)=><li key={i}>{h.concept}: “{h.excerpt}”</li>)}</ul>}
    {evaluation.missing.length>0&&<p>Review: {evaluation.missing.join(', ')}</p>}
    {evaluation.misconceptions.length>0&&<p className="text-red-800">Known misconception: {evaluation.misconceptions.join(', ')}</p>}
    {evaluation.manual_review&&<p>Manual review recommended.</p>}
    <p>Reference outline: {evaluation.reference_outline.join(' · ')}</p>
    {evaluation.recommendations.map(t=><p key={t}>{t}</p>)}
    {evaluation.limitations.map(t=><p className="text-xs text-charcoal-600" key={t}>{t}</p>)}
    {evaluation.provider_observations?.map((o,i)=><p key={i}>Provider-supported observation: {o.concept} · “{o.excerpt}”</p>)}
  </div>;
}
type SpeechInstance = {
  continuous:boolean; interimResults:boolean; lang:string;
  onresult:((event:{results:ArrayLike<ArrayLike<{transcript:string}>>})=>void)|null;
  onerror:((event?:{error?:string})=>void)|null; onend:(()=>void)|null;
  start:()=>void; stop:()=>void;
};
function VoiceInput({append}:{append:(text:string)=>void}) {
  const speech=window as typeof window & {SpeechRecognition?:new()=>SpeechInstance;webkitSpeechRecognition?:new()=>SpeechInstance};
  const Recognition=speech.SpeechRecognition??speech.webkitSpeechRecognition;
  const active=useRef<SpeechInstance|null>(null);
  const [recording,setRecording]=useState(false);
  const [message,setMessage]=useState('');
  const [speechLanguage,setSpeechLanguage]=useState('en-IN');
  useEffect(()=>()=>{const current=active.current;active.current=null;if(current){current.onresult=null;current.onerror=null;current.onend=null;try{current.stop();}catch{/* already stopped */}}},[]);
  if(!Recognition)return <p className="text-xs text-charcoal-600">Voice input is unavailable in this browser. Type your answer above.</p>;
  function start(){
    if(!Recognition||recording)return;
    const instance=new Recognition();
    instance.continuous=false;instance.interimResults=false;instance.lang=speechLanguage;
    instance.onresult=e=>{if(active.current!==instance)return;append(Array.from(e.results).map(result=>result[0].transcript).join(' '));setMessage('Transcription added. Review and edit before submitting.');};
    instance.onerror=e=>{if(active.current!==instance)return;setMessage(e?.error==='not-allowed'?'Microphone permission denied. Continue typing.':'Voice recognition unavailable. Continue typing.');setRecording(false);active.current=null;};
    instance.onend=()=>{if(active.current!==instance)return;setRecording(false);active.current=null;};
    try{active.current=instance;instance.start();setRecording(true);setMessage('Listening for speech…');}
    catch{active.current=null;setMessage('Voice input could not start. Continue typing.');setRecording(false);}
  }
  return <div className="space-y-1 text-sm"><p className="text-xs">Optional browser speech recognition may process audio through the browser vendor. Nexora stores editable text only.</p><Field label="Recognition language"><select className={inputClass} value={speechLanguage} disabled={recording} onChange={e=>setSpeechLanguage(e.target.value)}><option value="en-IN">English (India)</option><option value="en-US">English (US)</option><option value="en-GB">English (UK)</option><option value="hi-IN">Hindi (India)</option></select></Field><Button type="button" variant="outline" disabled={recording} onClick={start}>Start voice input</Button> <Button type="button" variant="outline" disabled={!recording} onClick={()=>{try{active.current?.stop();setMessage("Recording stopped; waiting for transcription.");}catch{setRecording(false);active.current=null;}}}>Stop voice input</Button><p role="status">{recording?'Microphone recording active':message}</p></div>;
}
function AnswerEditor({session,busy,onCommand}:{session:Session;busy:boolean;onCommand:(path:string,body:Record<string,unknown>,method?:string)=>Promise<boolean>}) {
  const question=session.current_question;
  const [answer,setAnswer]=useState(session.draft.answer??'');
  const [code,setCode]=useState(session.draft.code??'');
  const [language,setLanguage]=useState<Answer['language']>(session.draft.language??'Python');
  useEffect(()=>()=>{if('speechSynthesis' in window)window.speechSynthesis.cancel();},[]);
  if(!question)return null;
  const payload={question_id:question.id,answer,code:question.kind==='coding'?code:'',language:question.kind==='coding'?language:null,skip:false};
  return <Panel><PanelHeader title="Current question"/><PanelBody className="space-y-3">
      <div className="flex flex-wrap gap-2 text-sm text-charcoal-600"><span>{question.topic}</span><span>· {question.difficulty}</span><span>· {question.generation.actual}</span></div>
      <p className="text-lg font-semibold">{question.text}</p>
      <p className="text-xs">{question.selection_reason}</p>
      {question.evidence.map(e=><p key={e.id} className="text-sm">Confirmed {e.type}: {e.label} · revision {e.revision}</p>)}
      {question.requirements.map(r=><p key={r.value} className="text-sm">Job requirement: {r.value} · {r.group}</p>)}
      {question.kind==='coding'&&<><p className="text-sm">Constraints: {question.constraints}</p><p className="font-mono text-sm">Input: {question.example_input}<br/>Output: {question.example_output}</p><Field label="Programming language"><select value={language??'Python'} onChange={e=>setLanguage(e.target.value as Answer['language'])} className={inputClass}><option>Python</option><option>Java</option><option>JavaScript</option></select></Field><Field label="Code editor"><textarea aria-label="Code editor" spellCheck={false} className={inputClass+' font-mono'} rows={12} maxLength={20000} value={code} onChange={e=>setCode(e.target.value)}/></Field><p className="text-xs">Code review is available. Execution-based test results are unavailable.</p></>}
      <Field label={question.kind==='coding'?'Approach and complexity':'Your answer'}><textarea aria-label="Your answer" value={answer} onChange={e=>setAnswer(e.target.value)} rows={7} maxLength={12000} className={inputClass}/></Field>
      <VoiceInput append={text=>setAnswer(current=>(current+' '+text).trim().slice(0,12000))}/>
      {'speechSynthesis' in window&&<Button type="button" variant="outline" onClick={()=>{window.speechSynthesis.cancel();window.speechSynthesis.speak(new SpeechSynthesisUtterance(question.text));}}>Read question aloud</Button>}
      {'speechSynthesis' in window&&<Button type="button" variant="outline" onClick={()=>window.speechSynthesis.cancel()}>Stop question playback</Button>}
      <div className="flex flex-wrap gap-2">
        <Button disabled={busy} onClick={()=>void onCommand('draft',payload,'PUT')}>Save response</Button>
        <Button disabled={busy} onClick={()=>void onCommand('answer',payload)}>Submit answer</Button>
        <Button disabled={busy} variant="outline" onClick={()=>void onCommand('answer',{...payload,skip:true})}>Skip question</Button>
        <Button disabled={busy} variant="outline" onClick={()=>void (async()=>{if(await onCommand('draft',payload,'PUT'))await onCommand('transition',{action:'pause'});})()}>Save and pause</Button>
      </div>
    </PanelBody></Panel>;
}
function SessionRecord({initial}:{initial:Session}) {
  const [session,setSession]=useState(initial);
  const [elapsed,setElapsed]=useState(initial.elapsed_seconds);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const [scheduleStatus,setScheduleStatus]=useState('');
  const currentRef=useRef(initial);
  useEffect(()=>{
    const start=Date.now();const timer=setInterval(()=>setElapsed(session.elapsed_seconds+(session.status==='in_progress'?Math.floor((Date.now()-start)/1000):0)),1000);
    return ()=>clearInterval(timer);
  },[session.elapsed_seconds,session.status]);
  async function command(path:string,body:Record<string,unknown>,method='POST') {
    setBusy(true);setError('');
    try{const next=await interviewCommand(currentRef.current,path,body,method);currentRef.current=next;setSession(next);setElapsed(next.elapsed_seconds);}
    catch(f){setError(messageFor(f));throw f;}
    finally{setBusy(false);}
  }
  const run=async(path:string,body:Record<string,unknown>,method='POST')=>{try{await command(path,body,method);}catch{/* error displayed */}};
  async function schedule(e:FormEvent<HTMLFormElement>){
    e.preventDefault();setBusy(true);setError('');const f=new FormData(e.currentTarget);
    try{const event=eventInput(f);await scheduleInterview(currentRef.current,event.start,formText(f,'timezone'));setScheduleStatus('Practice added to Career Calendar.');}
    catch(failure){setError(messageFor(failure));}finally{setBusy(false);}
  }
  return <div className="space-y-4">
    <div className="flex gap-3"><Link to="/app/interview-prep" className="text-sm underline">Back to interview centre</Link><Link to={"/app/copilot?scope=interview&interview="+session.id} className="text-sm underline">Ask Copilot</Link></div>
    <div className="flex flex-wrap justify-between gap-2"><div><h2 className="text-xl font-extrabold">{session.config.role||'Interview practice'}</h2><p>{session.config.mode} · {session.status.replace('_',' ')} · {session.config.feedback}</p></div><div><p>{session.turns.length}/{session.config.questions} questions answered</p><progress aria-label="Questions answered" className="w-full accent-indigo-600" max={session.config.questions} value={session.turns.length}/><p className="text-sm">Elapsed {Math.floor(elapsed/60)}m {elapsed%60}s · {session.remaining_questions} remaining</p></div></div>
    {error&&<RequestError message={error}/>}
    <SplitWorkspace name="interview" primary="right" initial={32}><div><Panel><PanelHeader title="Preparation summary"/><PanelBody className="space-y-2">
      <p>{session.context.preparation_summary}</p><p className="text-sm">{session.context.job_title&&session.context.job_title+' · '+session.context.company}{session.context.degree&&' · '+session.context.degree}{session.context.academic_branch&&' · '+session.context.academic_branch}</p>
      <p className="text-sm">{session.context.topics.join(' · ')}</p><p className="text-xs">{session.context.evidence_count} scoped evidence-linked questions available.</p>
      {session.config.requested_questions!==session.config.questions&&<p className="text-xs">Available distinct questions limited the session to {session.config.questions}.</p>}
    </PanelBody></Panel>
</div><div className="space-y-4">
    {session.status==='draft'&&<div className="next93"><small>SESSION PLAN</small><h3>{session.config.questions} questions</h3><p>{session.config.feedback==='practice'?'Review feedback after each answer.':'Review your feedback when the session ends.'}</p></div>}
      {session.status==='draft'&&<Button disabled={busy} onClick={()=>void run('transition',{action:'start'})}>Start interview</Button>}
      {session.status==='paused'&&<Button disabled={busy} onClick={()=>void run('transition',{action:'resume'})}>Resume interview</Button>}
      {['draft','paused','in_progress'].includes(session.status)&&<div className="flex flex-wrap gap-2">
        {session.status!=='draft'&&<Button disabled={busy} variant="outline" onClick={()=>void run('transition',{action:'complete'})}>Complete interview</Button>}
        <Button disabled={busy} variant="danger" onClick={()=>{if(window.confirm('Abandon this interview? Submitted answers will remain in history.'))void run('transition',{action:'abandon',confirmed:true});}}>Abandon interview</Button>
      </div>}
    {session.status==='in_progress'&&session.current_question&&<AnswerEditor key={session.current_question.id} session={session} busy={busy} onCommand={async(path,body,method)=>{try{await command(path,body,method);return true;}catch{return false;}}}/>}
    {session.status==='paused'&&<p role="status">Interview paused. Saved response is retained.</p>}
    {session.report&&<Panel><PanelHeader title="Interview feedback report"/><PanelBody className="space-y-2">
      <p className="font-bold">Overall technical concept coverage: {session.report.average===null?'No scored technical answers':session.report.average+'%'}</p><p>{session.report.scored_answers} scored answers · {session.report.answers} recorded responses</p>
      {Object.entries(session.report.topics).map(([topic,item])=><p key={topic}>{topic} · {item.attempts} attempts · {item.average??'Manual review'} · Review {item.missing?.join(', ')||'no listed gaps'}</p>)}
      <p>Strong areas: {session.report.strengths.join(', ')||'Insufficient evidence'}</p><p>Improvement areas: {session.report.weaknesses.join(', ')||'No listed gaps'}</p>
      <p>Difficulty progression: {Object.entries(session.report.difficulty).map(([k,v])=>k+' '+v).join(' · ')}</p>
      {session.report.limitations.map(t=><p className="text-xs" key={t}>{t}</p>)}
      {session.recommendations.map(r=><div key={r.topic} className="flex flex-wrap gap-2 items-center border-t py-2"><label><input type="checkbox" checked={r.done} disabled={busy} onChange={e=>void run('recommendations',{topic:r.topic,done:e.target.checked},'PUT')}/> {r.topic}: {r.concepts.join(', ')}</label><Link className="underline" to={'/app/interview-prep?mode=weakness&topic='+encodeURIComponent(r.topic)}>Practice topic</Link></div>)}
    </PanelBody></Panel>}
    </div></SplitWorkspace>
    <Panel><PanelHeader title="Answer history"/><PanelBody className="space-y-3">
      {session.turns.length===0&&<p>No submitted answers yet.</p>}
      {session.turns.map(t=><details key={t.id} open={session.status==='completed'||session.config.feedback==='practice'} className="border rounded-lg p-3"><summary className="font-semibold">Question {t.ordinal} · {t.question.topic} · {t.question.difficulty}</summary><p className="my-2">{t.question.text}</p><p className="whitespace-pre-wrap break-words text-sm">{t.response.skip?'Skipped':t.response.answer||'No text response'}</p>{t.response.code&&<pre className="whitespace-pre-wrap break-all text-xs p-2 border">{t.response.code}</pre>}{t.evaluation?<Feedback evaluation={t.evaluation}/>:<p className="text-sm">Detailed feedback is deferred until the end.</p>}{session.status==="completed"&&<Link className="text-sm underline" to={"/app/interview-prep?mode="+session.config.mode+"&retrySession="+session.id+"&retryQuestion="+encodeURIComponent(t.question.id)+(session.context.job_id?"&job="+session.context.job_id:"")}>Retry this question</Link>}</details>)}
    </PanelBody></Panel>
    {['draft','paused','in_progress'].includes(session.status)&&<Panel><PanelHeader title="Schedule Nexora practice"/><PanelBody><form onSubmit={schedule} className="grid sm:grid-cols-2 gap-3">
      <Field label="Practice date"><input name="date" type="date" required className={inputClass}/></Field><Field label="Practice time"><input name="time" type="time" required className={inputClass}/></Field>
      <Field label="Timezone"><TimezoneSelect/></Field>
      <Button type="submit" disabled={busy}>Schedule practice</Button>{scheduleStatus&&<p role="status">{scheduleStatus}</p>}
    </form></PanelBody></Panel>}
  </div>;
}
export function InterviewSessionPage() {
  const {sessionId=''}=useParams();
  const load=useCallback((signal:AbortSignal)=>getInterview(sessionId,signal),[sessionId]);
  const resource=useResource(load);
  return resource.data?<SessionRecord key={resource.data.id} initial={resource.data}/>:resource.error?<RequestError message={messageFor(resource.error)} retry={resource.reload}/>:<p role="status">Loading interview…</p>;
}




