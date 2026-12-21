import {BotAvatar} from 'bot-avatars';
import {ThinkingOrb} from 'thinking-orbs';
import FoldSend from '../../components/ui/fold-send';
import {useReducedMotion} from '../../lib/useReducedMotion';
import {SplitWorkspace} from '../../components/ui/SplitWorkspace';
import {VanishingInput} from '../../components/ui/vanishing-input';
import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { Button, Panel, PanelBody, PanelHeader } from '../../components/common/UIComponents';
import { apiFetch } from '../../lib/api';
import { getAnalytics,getLibrary } from '../../lib/applicationWorkflow';
import { listInterviews } from '../../lib/interviews';
import { createConversation, createProposal, deleteConversation, getConversation, getRoadmaps, listConversations, messageAction, options, patchConversation, resolveRef, sendMessage, type Context,type Conversation,type Message,type Proposal,type Ref } from '../../lib/copilot';
import { useResource } from '../workspace/useResource';
import { Field,inputClass,RequestError,TimezoneSelect } from '../workspace/WorkspaceUI';
import { formText,messageFor } from '../workspace/forms';
import { eventInput } from '../workspace/calendarInput';
import { ProposalCard } from './ProposalCard';

type Job={id:string;archived:boolean;job:{title:string;company:string}};
const loadJobs=(signal:AbortSignal)=>apiFetch<Job[]>('/api/v1/jobs',{signal});
const scopes=['auto','profile','job','application','interview','resume','roadmap','calendar'];

export function AssistantPage(){
  const [params]=useSearchParams();
  const navigate=useNavigate();
  const [query,setQuery]=useState('');
  const [archived,setArchived]=useState(false);
  const [selected,setSelected]=useState(()=>params.get('conversation')??'');
  const [context,setContext]=useState<Context>({scope:params.get('scope')??'auto',job_id:params.get('job'),application_id:params.get('application'),interview_id:params.get('interview'),document_id:params.get('document'),document_version:params.get('version')?Number(params.get('version')):null,roadmap_id:params.get('plan')});
  const [view,setView]=useState<{conversation:Conversation;messages:Message[];proposals:Proposal[]}>();
  const [text,setText]=useState('');
  const [particleMode,setParticleMode]=useState(false);
  const reduced=useReducedMotion();
  const [sent,setSent]=useState(0);
  const [intent,setIntent]=useState('');
  const [assist,setAssist]=useState(false);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const [copy,setCopy]=useState('');
  const [requestId,setRequestId]=useState(()=>crypto.randomUUID());
  const [action,setAction]=useState('save_opportunity');
  const chosen=useRef(selected);
  const loader=useCallback((signal:AbortSignal)=>listConversations(query,archived,signal),[query,archived]);
  const listing=useResource(loader);
  const catalogue=useResource(options);
  const jobs=useResource(loadJobs);
  const apps=useResource(getAnalytics);
  const interviews=useResource(listInterviews);
  const docs=useResource(getLibrary);
  const plans=useResource(getRoadmaps);
  const pending=view?.messages.some(m=>m.status==='pending');
  async function load(id:string){
    const data=await getConversation(id);
    if(chosen.current===id)setView(data);
    return data;
  }
  async function selectConversation(id:string){
    chosen.current=id;setSelected(id);setView(undefined);setError('');
    try{const data=await load(id);if(chosen.current===id)setContext(data.conversation.context);}
    catch(e){setError(messageFor(e));}
  }
  useEffect(()=>{
    const requested=params.get('conversation');
    if(!requested)return;
    let current=true;
    void getConversation(requested).then(data=>{
      if(current){chosen.current=requested;setSelected(requested);setView(data);setContext(data.conversation.context);}
    }).catch(e=>{if(current)setError(messageFor(e));});
    return ()=>{current=false;};
  },[params]);
  useEffect(()=>{
    if(!selected||!pending)return;
    const timer=setInterval(()=>{void getConversation(selected).then(data=>{if(chosen.current===selected)setView(data);}).catch(()=>{});},800);
    return()=>clearInterval(timer);
  },[pending,selected]);
  async function newConversation(){
    setBusy(true);setError('');
    try{const c=await createConversation(context);listing.reload();await selectConversation(c.id);}
    catch(e){setError(messageFor(e));}finally{setBusy(false);}
  }
  async function change(body:Record<string,unknown>){
    if(!selected)return;
    setBusy(true);setError('');
    try{await patchConversation(selected,body);await load(selected);listing.reload();}catch(e){setError(messageFor(e));}finally{setBusy(false);}
  }
  async function submitMessage(){
    if(!text.trim()||busy||pending)throw new Error('No message ready');
    setBusy(true);setError('');
    try{
      let id=selected;
      if(!id){const c=await createConversation(context);id=c.id;chosen.current=id;setSelected(id);}
      await sendMessage(id,text,intent,assist,requestId);
      setText('');if(particleMode)setSent(s=>s+1);setRequestId(crypto.randomUUID());
      await load(id);listing.reload();
    }catch(f){setError(messageFor(f));throw f;}finally{setBusy(false);}
  }
  function send(e:FormEvent<HTMLFormElement>){
    e.preventDefault();void submitMessage().catch(()=>{});
  }
  async function message(m:Message,kind:string){
    try{await messageAction(selected,m.id,kind);await load(selected);}catch(e){setError(messageFor(e));}
  }
  async function propose(kind:string,extra:Record<string,unknown>={}){
    if(!selected)return;setError('');
    try{await createProposal({kind,context,conversation_id:selected,assist,...extra});await load(selected);}catch(e){setError(messageFor(e));}
  }
  function actionForm(e:FormEvent<HTMLFormElement>){
    e.preventDefault();const f=new FormData(e.currentTarget);const date=formText(f,'date'),time=formText(f,'time');
    const extra:Record<string,unknown>={topic:formText(f,'topic')||undefined,title:formText(f,'title')||undefined,hours:Number(formText(f,'hours'))||undefined,timezone:formText(f,'timezone')||'Asia/Kolkata'};
    if(date&&time)extra.time=eventInput(f).start;
    void propose(action,extra);
  }
  async function reference(ref:Ref){
    try{const result=await resolveRef(ref);if(result.stale)setError('This evidence revision changed. Open the current record to review.');navigate(result.path);}
    catch(e){setError(messageFor(e));}
  }
  return <div className="precision-copilot"><header className="copilot-title"><BotAvatar type="clover" state={busy||pending?"working":"default"} size={40} paused={!!reduced||!busy&&!pending} shading="crisp" aria-hidden="true"/><div><h2>Career Copilot</h2><p>Evidence-grounded career guidance</p></div></header>
    {error&&<RequestError message={error}/>}
    <SplitWorkspace name="copilot" primary="right" initial={25}>
      <div className="copilot-side"><Panel><PanelHeader title="Conversations"/><PanelBody className="copilot-history space-y-3">
        <Button disabled={busy} onClick={()=>void newConversation()}>New conversation</Button>
        <Field label="Search conversations"><input aria-label="Search conversations" value={query} onChange={e=>setQuery(e.target.value)} className={inputClass}/></Field>
        <label className="text-sm"><input type="checkbox" checked={archived} onChange={e=>setArchived(e.target.checked)}/> Archived</label>
        {listing.loading&&<p role="status">Loading conversations…</p>}
        {listing.error&&<RequestError message={messageFor(listing.error)} retry={listing.reload}/>}
        {listing.data?.length===0&&<p className="text-sm">No conversations found.</p>}
        {listing.data?.map(c=><button key={c.id} aria-current={c.id===selected} type="button" className={'block w-full text-left border rounded p-2 '+(c.id===selected?'bg-canvas-100':'')} onClick={()=>void selectConversation(c.id)}><b className="break-words">{c.title}</b><p className="text-xs">{new Date(c.updated_at).toLocaleString()}</p></button>)}
      </PanelBody></Panel>
        <details className="copilot-context"><summary>Context and evidence settings</summary><PanelBody className="space-y-3">
          <div className="grid gap-2 sm:grid-cols-2">
            <Field label="Context scope"><select className={inputClass} value={context.scope} onChange={e=>setContext(c=>({...c,scope:e.target.value}))}>{scopes.map(s=><option key={s}>{s}</option>)}</select></Field>
            <Field label="Opportunity context"><select className={inputClass} value={context.job_id??''} onChange={e=>setContext(c=>({...c,job_id:e.target.value||null,application_id:null}))}><option value="">No selected opportunity</option>{jobs.data?.filter(j=>!j.archived).map(j=><option key={j.id} value={j.id}>{j.job.title} · {j.job.company}</option>)}</select></Field>
            <Field label="Application context"><select className={inputClass} value={context.application_id??''} onChange={e=>setContext(c=>({...c,application_id:e.target.value||null,job_id:null}))}><option value="">No selected application</option>{apps.data?.applications.map(a=><option key={a.id} value={a.id}>{a.role} · {a.company}</option>)}</select></Field>
            <Field label="Interview context"><select className={inputClass} value={context.interview_id??''} onChange={e=>setContext(c=>({...c,interview_id:e.target.value||null}))}><option value="">No selected interview</option>{interviews.data?.map(i=><option key={i.id} value={i.id}>{i.config.role||i.config.mode} · {i.status}</option>)}</select></Field>
            <Field label="Resume Studio document"><select className={inputClass} value={context.document_id??''} onChange={e=>{const d=docs.data?.find(x=>x.id===e.target.value);setContext(c=>({...c,document_id:d?.id??null,document_version:d?.head??null}));}}><option value="">No selected document</option>{docs.data?.map(d=><option key={d.id} value={d.id}>{d.title} v{d.head}</option>)}</select></Field>
            <Field label="Roadmap context"><select className={inputClass} value={context.roadmap_id??''} onChange={e=>setContext(c=>({...c,roadmap_id:e.target.value||null}))}><option value="">Active or no selected roadmap</option>{plans.data?.map(p=><option key={p.id} value={p.id}>{p.title}</option>)}</select></Field>
          </div>
          {selected&&<Button disabled={busy} onClick={()=>void change({context})}>Save conversation context</Button>}
          <p className="text-xs text-charcoal-600">Selected records are resolved on the server. With consent, AI can use recent questions in this conversation to offer personalized guidance. Verified facts and actions remain controlled by Nexora.</p>
        </PanelBody></details>
        {view&&<details className="copilot-context" open={view.proposals.length>0}><summary>Action proposals ({view.proposals.length})</summary><PanelBody className="space-y-3">
          {view.proposals.map(p=><ProposalCard key={p.id+p.status} initial={p} onChange={()=>void load(selected)}/>)}
          <form onSubmit={actionForm} className="space-y-2">
            <Field label="Action type"><select className={inputClass} value={action} onChange={e=>setAction(e.target.value)}>{Object.entries(catalogue.data?.actions??{}).map(([k,v])=><option value={k} key={k}>{v}</option>)}</select></Field>
            <Field label="Topic or role (if needed)"><input name="topic" className={inputClass}/></Field>
            <Field label="Title (optional)"><input name="title" className={inputClass}/></Field>
            <div className="grid sm:grid-cols-2 gap-2"><Field label="Date"><input type="date" name="date" className={inputClass}/></Field><Field label="Time"><input type="time" name="time" className={inputClass}/></Field><Field label="Timezone"><TimezoneSelect/></Field><Field label="Estimated hours"><input type="number" min={1} max={40} name="hours" className={inputClass}/></Field></div><Button type="submit" disabled={busy}>Preview exact action</Button>
          </form>
        </PanelBody></details>}
</div>
      <div className="space-y-3 min-w-0">
        <section className="copilot-conversation"><PanelBody className="copilot-thread">{view&&<>
          <details className="copilot-thread-menu"><summary>Conversation options</summary><form className="flex flex-wrap gap-2" onSubmit={e=>{e.preventDefault();void change({title:formText(new FormData(e.currentTarget),'title')});}}>
            <input name="title" key={view.conversation.title} defaultValue={view.conversation.title} aria-label="Rename conversation" className={inputClass} maxLength={120}/><Button disabled={busy} type="submit">Rename</Button>
            <Button type="button" variant="outline" disabled={busy} onClick={()=>void change({archived:!view.conversation.archived})}>{view.conversation.archived?'Restore':'Archive'}</Button>
            <Button type="button" variant="danger" onClick={()=>{if(window.confirm('Clear conversation messages and hide this history? Executed action records remain.'))void deleteConversation(selected).then(()=>{chosen.current='';setSelected('');setView(undefined);listing.reload();}).catch(e=>setError(messageFor(e)));}}>Delete conversation</Button>
          </form></details>
          <div className="copilot-messages" aria-live="polite">
            {view.messages.length===0&&<p className="text-sm">Ask about your career records to begin.</p>}
            {view.messages.map(m=><article key={m.id} className={'rounded-lg p-3 break-words '+(m.role==='student'?'bg-steel-50':'bg-canvas-50 border')}>
              <p className="text-xs font-bold">{m.role==='student'?'You':'Nexora'} · {m.status}</p>
              {m.status==='pending'&&<div className="flex items-center gap-2"><ThinkingOrb state="working" size={20} paused={!!reduced} aria-hidden="true"/><span>Retrieving context and preparing response…</span><Button variant="outline" onClick={()=>void message(m,'cancel')}>Cancel generation</Button></div>}
              {(m.status==='failed'||m.status==='cancelled')&&<><p>{m.result.error??'Response cancelled.'}</p><Button onClick={()=>void message(m,'retry')}>Retry response</Button></>}
              {m.content&&<p className="whitespace-pre-wrap text-sm mt-2">{m.content}</p>}
              {m.result.execution&&<p className="text-xs mt-2">{m.result.execution.actual} {m.result.execution.model??''} · {m.result.execution.reason??m.result.execution.outcome}</p>}
              {m.result.references&&m.result.references.length>0&&<details className="mt-2"><summary>Evidence references ({m.result.references.length})</summary>{m.result.references.map(r=><button className="block text-left underline text-xs" key={r.type+r.id} onClick={()=>void reference(r)}>{r.type} · {r.label} · {r.revision}</button>)}</details>}
              {m.role==='assistant'&&m.content&&<button className="underline text-xs" onClick={()=>void navigator.clipboard.writeText(m.content).then(()=>setCopy('Response copied.')).catch(()=>setCopy('Clipboard unavailable.'))}>Copy response</button>}
              {m.result.suggestions&&<div className="flex flex-wrap gap-2 mt-2">{m.result.suggestions.map(s=>s.path?<Link className="underline text-sm" key={s.label} to={s.path}>{s.label}</Link>:<Button key={s.label} variant="outline" onClick={()=>void propose(s.action??'')}>{s.label}</Button>)}</div>}
            </article>)}
          </div>
          </>} {!view&&<div className="copilot-welcome"><BotAvatar type="clover" size={82} paused={true} shading="smooth" aria-hidden="true"/><h3>What would you like to work on?</h3><p>Ask a question or choose a practical starting point.</p><div>{["Review my career evidence","Help me find suitable roles","Plan my next week","Prepare for an interview"].map(q=><button type="button" key={q} onClick={()=>setText(q)}>{q}</button>)}</div></div>}<p role="status" className="text-xs">{copy}</p>
          <form onSubmit={send} className="copilot-composer space-y-2">
            <details className="copilot-advanced"><summary>Advanced message options</summary><Field label="Intent (optional)"><select className={inputClass} value={intent} onChange={e=>setIntent(e.target.value)}><option value="">Detect intent</option>{Object.entries(catalogue.data?.intents??{}).map(([k,v])=><option key={k} value={k}>{v}</option>)}</select></Field></details>
            <Field label="Message"><VanishingInput value={text} onChange={setText} success={sent}/></Field>
            <label className="text-xs"><input type="checkbox" checked={assist} onChange={e=>setAssist(e.target.checked)}/> Use consented external AI</label>
            <div className="copilot-send-row"><label className="text-xs"><input type="checkbox" checked={particleMode} onChange={e=>setParticleMode(e.target.checked)}/> Use particle animation when sending</label>{busy&&<ThinkingOrb state="working" size={20} paused={!!reduced} aria-hidden="true"/>}{particleMode?<Button type="submit" disabled={busy||pending||view?.conversation.archived||!text.trim()}>Send message</Button>:<FoldSend disabled={busy||pending||view?.conversation.archived||!text.trim()} onSend={submitMessage}/>}</div>
          </form>
        </PanelBody></section>
      </div>
    </SplitWorkspace></div>;
}
