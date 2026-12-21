import {ArrowRight, Briefcase, House, LogIn, Search} from 'lucide-react';
import {Brand} from '../../components/ui/Brand';
import {TubelightNavbar} from '../../components/ui/tubelight-navbar';
import {SplitWorkspace} from '../../components/ui/SplitWorkspace';
import {ProviderLabel} from '../workspace/AISettings';
import {useState,type FormEvent} from 'react';
import {Link,useNavigate,useParams} from 'react-router-dom';
import {apiFetch} from '../../lib/api';
import {Button} from '../../components/common/UIComponents';
import {useResource} from './useResource';
import {inputClass,RequestError} from './WorkspaceUI';
import {messageFor} from './forms';
import {visible,safeLink,type Job,type Row,type Match,type Requirement} from './jobFilters';

const root='/api/v1/jobs';
const list=(signal:AbortSignal)=>apiFetch<Row[]>(root,{signal});
const health=(signal:AbortSignal)=>apiFetch<{enabled:boolean;india_enabled?:boolean;state:string}>(root+'/providers',{signal});
const panel='rounded-xl border border-charcoal-200 bg-white p-5 space-y-4 break-words min-w-0';
const link='font-semibold text-steel-700 underline';
const fields:Record<string,string>={title:'Job title',company:'Company',required:'Required skills',preferred:'Preferred skills',qualifications:'Required qualifications',preferred_qualifications:'Preferred qualifications',degree:'Degree',branch:'Branch',year:'Graduation year',cgpa:'Minimum CGPA',scale:'Grading scale',backlogs:'Maximum backlogs',years:'Minimum experience in years',experience_kind:'Experience category (Professional employment, Internship, Research, Freelance)',experience_focus:'Relevant experience skill or phrase',max_years:'Maximum experience in years',authorization:'Work authorization',availability:'Joining date',relocation:'Required relocation',required_mode:'Required work mode',certificate:'Required certification',residence:'Required country of residence',location:'Location',employment:'Employment type',mode:'Work mode',salary:'Salary',deadline:'Application deadline',url:'Application URL',reference:'Campus or recruiter reference'};
const numbers=['year','cgpa','scale','backlogs','years','max_years'];
const post=(path:string,body?:Job,method='POST')=>apiFetch<{id:string}>(root+path,{method,body:JSON.stringify(body)});
function Source({job}:{job:Job}){
 const href=safeLink(job.url);
 return href?<a className={link} href={href} target="_blank" rel="noopener noreferrer">Open original source{job.source==='Remotive'?' on Remotive':''}</a>:null;
}
function IndiaSearch({enabled}:{enabled:boolean}){
 const [query,setQuery]=useState('internship');
 const [rows,setRows]=useState<Job[]>();
 const [loading,setLoading]=useState(false);
 const [error,setError]=useState('');
 async function search(){
  setLoading(true);setError('');
  try{setRows(await apiFetch<Job[]>(root+'/india-search?q='+encodeURIComponent(query)))}
  catch(err){setRows(undefined);setError(messageFor(err))}finally{setLoading(false)}
 }
 return <details className="precision-filters"><summary>India search · Jooble {enabled?"available":"unavailable"}</summary>
 {enabled?<><label>Keyword<input className={inputClass} maxLength={100} value={query} onChange={e=>setQuery(e.target.value)}/></label>
 <Button onClick={()=>void search()} disabled={loading}>Search India jobs</Button></>:<p>Awaiting an authorized Jooble India key.</p>}
 {error&&<p role="alert">{error}</p>}
 {rows?.length===0&&<p>No listings returned.</p>}
 {rows?.map(row=><article key={String(row.url)}><strong>{row.title} · {row.company}</strong>
 <p>{row.location} · {row.employment||'Employment type unavailable'} · Jooble · {String(row.retrieved)}</p>
 <Source job={row}/></article>)}</details>
}
export function JobStats(){
 const jobs=useResource(list),provider=useResource(health);
 const active=jobs.data?.filter(r=>!r.archived);
 return <div className={panel}><Link className={link} to="/app/jobs">Job discovery</Link>
 {active&&<p>{active.filter(r=>r.saved).length} saved opportunities · {active.filter(r=>r.result?.eligibility==='Eligible').length} eligible on reviewed criteria · {active.filter(r=>r.stale).length} outdated matches</p>}
 <p>Remotive · {provider.data?.state??'Checking'} · Add a campus opportunity manually at any time.</p><div className='space-y-2'><h3 className='font-semibold'>Reviewed opportunities</h3>{active?.filter(r=>!r.stale&&r.result?.eligibility==='Eligible'&&r.result.score!=null).sort((a,b)=>(b.result?.score??0)-(a.result?.score??0)).slice(0,4).map(r=><Link className='block border-t pt-2 text-sm' key={r.id} to={'/app/jobs/'+r.id}>{r.job.title} · {r.job.company}<small className='block'>{r.result?.score}% compatibility</small></Link>)}</div></div>
}
function Editor({row,done}:{row?:Row;done:(id?:string)=>void}){
 const [job,setJob]=useState<Job>(row?.job??{});
 const [key]=useState(()=>crypto.randomUUID());
 const [error,setError]=useState('');
 const [busy,setBusy]=useState(false);
 const [ai,setAI]=useState(false);
 const [citations,setCitations]=useState<{field:string;excerpt:string;value:string;uncertain:boolean}[]>([]);
 const [receipt,setReceipt]=useState<string|null>(null);
 const [notice,setNotice]=useState('');
 async function submit(e:FormEvent<HTMLFormElement>){
  e.preventDefault();setBusy(true);setError('');
  const data:Job={description:job.description};
  for(const k of Object.keys(fields)){
   const val=String(job[k]??'').trim();
   data[k]=['required','preferred'].includes(k)?val.split(',').map(x=>x.trim()).filter(Boolean):!val?null:numbers.includes(k)?Number(val):val;
  }
  try{
   if((e.nativeEvent as SubmitEvent).submitter?.getAttribute('value')==='review'){
    if(ai){
      const result=await apiFetch<{fields:Job;receipt:string|null;citations:typeof citations;execution:{actual:string;reason?:string}}>(root+'/review-ai',{method:'POST',body:JSON.stringify(data)});
      setReceipt(result.receipt);setCitations(result.citations);setJob({...job,...result.fields});setNotice(result.execution.actual+' · '+(result.execution.reason??'Review each suggestion.'));return
    }
    setReceipt(null);setCitations([]);
    const extracted=await apiFetch<Job>(root+'/review',{method:'POST',body:JSON.stringify(data)});
    setJob({...job,...extracted});setNotice(Object.keys(extracted).length?'Review extracted fields before saving.':'No labelled fields detected. Enter requirements below.');
   }else{
    const result=await post(row?'/'+row.id+'?revision='+row.revision:'/manual?key='+key,{...data,review_receipt:receipt},row?'PUT':'POST');done(result.id)
   }
  }catch(err){setError(messageFor(err))}finally{setBusy(false)}
 }
 return <form className={panel} onSubmit={submit}>
 <h2 className="text-xl font-bold">{row?'Edit opportunity':'Manual opportunity'}</h2>
 <label className="block">Job description<textarea className={inputClass} required rows={6} maxLength={50000} value={String(job.description??'')} onChange={e=>setJob({...job,description:e.target.value})}/></label>
 <p>Enter title and company, then review labelled lines such as “Required skills: Python, SQL”. Leave unknown fields blank. Separate skills with commas.</p>
 <label className="block"><input type="checkbox" checked={ai} onChange={e=>setAI(e.target.checked)}/> Request <ProviderLabel/> extraction from job text with AI consent</label>
 {citations.map((c,i)=><blockquote key={i}><strong>{c.field} · {c.value} {c.uncertain?'· Uncertain, verify manually':''}</strong><p>{c.excerpt}</p></blockquote>)}
 <Button type="submit" value="review" variant="outline" disabled={busy}>Review requirements</Button>
 <p role="status">{notice}</p>
 <div className="grid gap-3 sm:grid-cols-2">{Object.entries(fields).map(([k,label])=><label key={k}>{label}
 <input className={inputClass} value={String(job[k]??'')} required={k==='title'||k==='company'} type={numbers.includes(k)?'number':(k==='deadline'||k==='availability')?'date':k==='url'?'url':'text'} step="any" onChange={e=>setJob({...job,[k]:e.target.value})}/></label>)}</div>
 {error&&<RequestError message={error}/>}
 <div className="flex gap-3"><Button type="submit" disabled={busy}>Save opportunity</Button><Button type="button" variant="outline" onClick={()=>done()}>Cancel</Button></div></form>
}
function Breakdown({m}:{m:Match}){
 return <section className={panel}><h3 className="text-lg font-bold">{m.eligibility} · {m.score==null?'Insufficient information':m.score+'% compatibility'}</h3>
 <p>Reviewed constraints only. Skill coverage measures confirmed evidence, not hiring probability. Check employer requirements independently.</p>
 {!m.checks.length&&<p>No structured eligibility rules supplied.</p>}
 {m.checks.map(c=><p key={c.criterion}>{c.criterion} · {c.need} · Your record {c.actual??'unknown'} · {c.status} · {c.reason}</p>)}
 {m.checks.filter(c=>c.evidence).map(c=><section key={c.criterion}>
 <h4 className="font-bold">Relevant experience</h4>
 <p>{c.evidence!.years.toFixed(2)} evidenced years{c.gap!=null?' · '+c.gap.toFixed(2)+' years below requirement':''}</p>
 {c.evidence!.references.map(r=><p key={r.id}>{r.category} · {r.excerpt} · revision {r.revision}</p>)}
 {!!c.evidence!.missing_dates.length&&<p>Dates need review · {c.evidence!.missing_dates.join(', ')}</p>}
 </section>)}
 {m.preferences?.map(p=><p key={p.field}>{p.field} · {p.value} · {p.aligned?'Matches a preference':'Outside listed preferences'}</p>)}
 {!!m.related?.length&&<><h4 className="font-bold">Related confirmed evidence</h4>
 {m.related.map(r=><p key={r.id+r.topic}>{r.topic} · {r.type} · {r.field} · {r.excerpt} (revision {r.revision})</p>)}</>}
 <h4 className="font-bold">Score breakdown</h4><p>Weighted average of applicable components</p>
 {m.components.map(c=><p key={c.name}>{c.name} · {c.score}% · weight {c.weight} · {c.reason}</p>)}
 <h4 className="font-bold">Confirmed evidence</h4>
 {m.evidence.map((e,i)=><div key={i}>{e.skill} · {e.group}{e.references.map((r,j)=><p key={j}>{r.label} · {r.source} {r.type} · revision {r.revision} · {r.id}</p>)}</div>)}
 <h4 className="font-bold">Skill and eligibility gaps</h4>
 {m.gaps.map((g,i)=><p key={i}>{g.group} · {g.name} · {g.reason}. {g.action}</p>)}
 <small>{m.algorithm} · {new Date(m.calculated).toLocaleString()}</small></section>
}
export function Opportunities({guest=false}:{guest?:boolean}){
 const {id}=useParams();
 const navigate=useNavigate();
 const jobs=useResource(guest?empty:list),provider=useResource(health);
 const [live,setLive]=useState<Row[]>([]);
 const [filters,filter]=useState<Record<string,string>>({});
 const [editing,edit]=useState(false);
 const [busy,setBusy]=useState(false);
 const [error,setError]=useState('');
 const [limit,setLimit]=useState(12);
 const [archive,setArchive]=useState(false);
 const [sort,setSort]=useState('Recent');
 const [open,setOpen]=useState('');
 const rows=jobs.data??[];
 const chosen=rows.find(r=>r.id===id);
 const candidates=[...rows.filter(r=>r.archived===archive),...(!archive?live.filter(x=>!rows.some(r=>r.source==='Remotive'&&r.job.external_id===x.job.external_id)):[])]
 const filtered=visible(candidates,filters);
 const hasFilters=Object.values(filters).some(value=>value.trim());
 const noMatches=hasFilters && candidates.length>0;
 const canSearch=!!provider.data?.enabled;

 if(sort==='Compatibility')filtered.sort((a,b)=>(b.result?.score??-1)-(a.result?.score??-1));
 if(sort==='Early career')filtered.sort((a,b)=>priority(a)-priority(b));
 async function act(fn:()=>Promise<unknown>){
  setBusy(true);setError('');try{await fn()}catch(e){setError(messageFor(e))}finally{setBusy(false)}
 }
 function action(name:string){return act(async()=>{await post('/'+id+'/'+name);jobs.reload()})}
 function search(){if(!canSearch||busy)return;return act(async()=>{
  const results=await apiFetch<Job[]>(root+'/public?q='+encodeURIComponent(filters.keyword??''));
  setLive(results.map(job=>({id:'live-'+job.external_id,job,source:'Remotive',saved:false,archived:false,state:'Listed at retrieval',revision:1,stale:false})));
  if(!results.length)setError('No provider results. Try another keyword.');
 })}
 function done(key?:string){edit(false);if(key){jobs.reload();navigate('/app/jobs/'+key)}}
 const Workspace=guest?"main":"div";
 const controls=<>{error&&<RequestError message={error}/>} {jobs.error&&<RequestError message={messageFor(jobs.error)} retry={jobs.reload}/>} {(jobs.loading||busy)&&<p role="status">Loading opportunities…</p>}</>;
 if(editing)return <Editor row={chosen} done={done}/>;
 if(id)return <div className="space-y-4 text-sm min-w-0"><Link className={link} to="/app/jobs">Back to jobs</Link>{controls}
 <SplitWorkspace name="opportunity" primary="right" initial={30}><section className={panel}><h3 className="font-semibold">Workspace opportunities</h3>{jobs.data?.filter(j=>!j.archived).map(j=><Link key={j.id} to={"/app/jobs/"+j.id} className={"block border-b pb-2 "+(j.id===id?"font-bold":"")}>{j.job.title} · {j.job.company}</Link>)}</section><div className="space-y-4"> {chosen?<><article className={panel}><Heading row={chosen}/><Description job={chosen.job}/><RequirementHistory key={chosen.id+":"+chosen.revision} id={chosen.id}/>
 {!!chosen.requirements?.length&&<details><summary>Requirement evidence</summary>
 <ul className="space-y-2">{chosen.requirements.map(r=><li key={r.id}>
 <strong>{fields[r.category]??r.category} · {r.value}</strong> · {r.classification} · revision {r.revision}
 <p>{r.excerpt??(r.source_type==='student_entry'?'Student-entered or corrected. No matching explicit excerpt.':'See the original posting for the supporting text.')}</p>
 </li>)}</ul></details>}

 <div className="flex flex-wrap gap-2">
 <Button disabled={busy} onClick={()=>action(chosen.saved?'unsave':'save')}>{chosen.saved?'Unsave':'Save job'}</Button>
 <Button disabled={busy} onClick={()=>action('match')}>{chosen.result||chosen.stale?'Recalculate match':'Calculate match'}</Button>
 {chosen.source==='manual'&&<Button variant="outline" onClick={()=>edit(true)}>Edit opportunity</Button>}
 <Button variant="outline" disabled={busy} onClick={()=>action(chosen.archived?'restore':'archive')}>{chosen.archived?'Restore':'Archive'}</Button>
 {chosen.application_id?<Link className={link} to={'/app/applications/'+chosen.application_id}>View tracked application</Link>:<Button disabled={busy} onClick={()=>action('track')}>Track interest</Button>}<Link className={link} to={'/app/interview-prep?job='+chosen.id}>Prepare for interview</Link><Link className={link} to={'/app/copilot?scope=job&job='+chosen.id}>Ask Copilot</Link><Link className={link} to={'/app/roadmap?job='+chosen.id}>Learning gaps</Link></div>
 <div className="flex gap-4"><Link className={link} to={'/app/studio?job='+chosen.id}>Tailor resume</Link><Link className={link} to={'/app/studio?letter=1&job='+chosen.id}>Prepare cover letter</Link></div>
 <p>Tracking records interest only. No application is submitted.</p></article>
 {chosen.stale&&<p role="status">Outdated match. Recalculate after changes.</p>}
 {chosen.result&&<Breakdown m={chosen.result}/>}</>:!jobs.loading&&<p>Opportunity unavailable.</p>}</div></SplitWorkspace></div>
 const selectedResult=filtered.find(r=>r.id===open)??filtered[0];
 return <div className={guest?'precision-public public-jobs':''}>{guest&&<header className="public-header"><Brand/><TubelightNavbar items={[{name:'Home',path:'/',icon:House},{name:'Opportunities',path:'/jobs',icon:Briefcase},{name:'Sign in',path:'/login',icon:LogIn}]}/><Link className="precision-signup" to="/signup">Create account <ArrowRight size={16}/></Link></header>}<Workspace className={'space-y-4 text-sm min-w-0 jobs-workspace '+(guest?'public-jobs-main':'')}>
 <section className="precision-jobs-search"><h2 className="text-2xl font-bold">Job discovery</h2><form className="job-search-bar" onSubmit={e=>{e.preventDefault();void search();}}><label className="primary-job-search"><span className="sr-only">Keyword</span><input className={inputClass} placeholder="Search by role, company or skill" value={filters.keyword??""} onChange={e=>filter({...filters,keyword:e.target.value})}/></label><Button type="submit" disabled={busy||!provider.data?.enabled}><Search size={16}/> Search Remotive</Button></form>
 <p>Remotive · {provider.error?'Unavailable':provider.data?.state??'Checking'}{canSearch&&' · Public listings are delayed by 24 hours. Remote roles may have country restrictions.'}</p>
 <div className="flex flex-wrap gap-3">
 {!guest&&<Button onClick={()=>edit(true)}>Add opportunity</Button>}
 
 {!guest&&<Button variant="outline" onClick={()=>setArchive(!archive)}>{archive?'Current':'Archived'}</Button>}
 {guest?<Link className={link} to="/login">Sign in for private matching</Link>:<Link className={link} to="/jobs">Public listings</Link>}</div>
 {provider.error&&<RequestError message={messageFor(provider.error)} retry={provider.reload}/>}
 <details className="precision-filters"><summary>Advanced filters</summary><div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
 {Object.entries({title:'Title',employment:'Employment type',location:'Location',mode:'Work mode',...(!guest?{score:'Minimum score'}:{})}).map(([k,v])=><label key={k}>{v}<input className={inputClass} value={filters[k]??''} onChange={e=>filter({...filters,[k]:e.target.value})}/></label>)}
 {!guest&&<><label>Eligibility<select className={inputClass} value={filters.eligibility??""} onChange={e=>filter({...filters,eligibility:e.target.value})}><option value="">Any</option>{['Eligible','Ineligible','Uncertain'].map(v=><option key={v}>{v}</option>)}</select></label>
 <label className="self-center"><input type="checkbox" checked={filters.saved==="yes"} onChange={e=>filter({...filters,saved:e.target.checked?'yes':''})}/> Saved only</label></>}
 <label>Sort<select className={inputClass} onChange={e=>setSort(e.target.value)}><option>Recent</option><option>Early career</option><option>Compatibility</option></select></label></div></details></section>
 {controls}
 {!guest&&<IndiaSearch enabled={!!provider.data?.india_enabled}/>}
 <div className="job-results-layout"><section className="job-results-list" aria-label="Opportunity results"><div className="job-results-header"><h3>Opportunities</h3><span>{filtered.length} {filtered.length===1?"result":"results"}</span></div>
 {!filtered.length&&!jobs.loading&&!jobs.error&&!busy&&<div className="job-empty">
   <Briefcase size={29}/>
   <h3>{noMatches?'No matching opportunities':archive?'No archived opportunities':
     canSearch?'Search public listings':provider.loading?'Checking public listings':'Public search is unavailable'}</h3>
   <p>{noMatches?'Try a broader keyword or clear your filters.':
     archive?'Jobs you archive will appear here.':
     canSearch?'Enter a job title or skill above to search Remotive.':
     provider.loading?'Checking whether Remotive is available.':
     guest?'You can still track a role you found elsewhere after signing in.':
     'Use Add opportunity to track a role from a campus notice or another job board.'}</p>
   {hasFilters&&<Button variant="outline" onClick={()=>filter({})}>Clear filters</Button>}
 </div>}
 {filtered.slice(0,limit).map(r=><button className="precision-job-row" type="button" aria-pressed={selectedResult?.id===r.id} key={r.id} onClick={()=>setOpen(r.id)}><strong>{r.job.title}</strong><span>{r.job.company} · {r.job.location||'Location unspecified'}</span><small>{r.source} {r.saved?' · Saved':''} {r.result?.score!=null?' · '+r.result.score+'% compatibility':''}</small></button>)}
 {filtered.length>limit&&<Button onClick={()=>setLimit(limit+12)}>Show more</Button>}</section>{selectedResult&&<section className="job-result-detail" aria-label="Opportunity details"><Heading row={selectedResult}/><Description job={selectedResult.job}/>{selectedResult.id.startsWith('live-')?(!guest&&<Button disabled={busy} onClick={()=>act(async()=>done((await post('/import/'+selectedResult.job.external_id)).id))}>Add to workspace</Button>):<Link className="nx-primary" to={'/app/jobs/'+selectedResult.id}>View opportunity <ArrowRight size={16}/></Link>}</section>}</div></Workspace></div>
}
async function empty():Promise<Row[]>{return []}
function priority(row:Row){return /intern|graduate|junior|entry.level/i.test(String(row.job.title))?0:/senior|lead|principal/i.test(String(row.job.title))?2:1}
function Heading({row:r}:{row:Row}){
 const j=r.job;
 return <><h3 className="text-lg font-bold">{j.title} · {j.company}</h3><p>{[r.source,j.location,j.mode,j.employment,r.state,r.saved?'Saved':'',r.stale?'Outdated':r.result?.eligibility,r.result?.score!=null?r.result.score+'%':''].filter(Boolean).join(' · ')}</p>
 {j.retrieved&&<p>Retrieved {String(j.retrieved)} · Published {j.published??'unknown'}</p>}<Source job={j}/></>
}
function RequirementHistory({id}:{id:string}){
 const [revisions,setRevisions]=useState<Requirement[]>();
 const [error,setError]=useState('');
 async function show(){
   try {setRevisions(await apiFetch<Requirement[]>(root+'/'+id+'/requirement-history'))}
   catch(err){setError(messageFor(err))}
 }
 return <div><Button variant="outline" onClick={()=>void show()}>Show requirement history</Button>
 {error&&<p role="alert">{error}</p>}
 {revisions?.map(r=><p key={r.id+':'+r.revision}>
  {fields[r.category]??r.category} · {r.value} · revision {r.revision} · {r.status??'active'}
  {r.removed_at&&' · removed '+new Date(r.removed_at).toLocaleString()}
  {r.excerpt&&' · '+r.excerpt}
 </p>)}</div>
}
function Description({job}:{job:Job}){
 return <><p className="whitespace-pre-wrap">{job.description}</p>{Object.entries(fields).filter(([k])=>!['url','title','company'].includes(k)&&String(job[k]??'')).map(([k,v])=><p key={k}><strong>{v}</strong> · {String(job[k])}</p>)}</>
}
