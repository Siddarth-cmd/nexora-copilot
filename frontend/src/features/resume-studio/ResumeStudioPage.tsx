import {useReducedMotion} from '../../lib/useReducedMotion';
import type {RefObject} from 'react';
import {FileText, Plus} from 'lucide-react';
import {ThinkingOrb} from 'thinking-orbs';
import {DistortionWave} from 'distortion-waves';
import {SplitWorkspace} from '../../components/ui/SplitWorkspace';
import {ProviderLabel} from '../workspace/AISettings';
import {matchesProposal} from './editor';
import {useEffect,useState,useRef} from 'react';
import type {Execution} from '../workspace/AISettings';
import {Link,useBlocker,useSearchParams} from 'react-router-dom';
import {apiFetch} from '../../lib/api';
import {Button} from '../../components/common/UIComponents';
import {useResource} from '../workspace/useResource';
import {inputClass,RequestError} from '../workspace/WorkspaceUI';
import {messageFor} from '../workspace/forms';
import {changes,downloadable,order,type Content,type Block} from './editor';

// A one-shot reveal should never play again when a user returns to the preview.
function GenerationNotice({source}:{source:RefObject<HTMLButtonElement|null>}) {
 const host=useRef<HTMLDivElement>(null);
 const reduced=useReducedMotion();
 const [skipped,skip]=useState(()=>document.hidden);
 useEffect(()=>{
  const element=host.current;
  if (!element || skipped) return;
  const onVisibility=()=>{if(document.hidden)skip(true)};
  const observer=new IntersectionObserver(([entry])=>{if(!entry.isIntersecting)skip(true)});
  observer.observe(element);
  document.addEventListener('visibilitychange',onVisibility);
  return ()=>{observer.disconnect();document.removeEventListener('visibilitychange',onVisibility)};
 },[skipped]);
 return <div ref={host}>{skipped||reduced
  ? <div className="precision-preview-ready">Document generated · review the evidence before approval</div>
  : <DistortionWave revealed source={source} type="vertical" revealedContent={<div className="precision-preview-ready">Document generated · review the evidence before approval</div>}><div className="precision-preview-ready">A document is available after successful generation.</div></DistortionWave>}</div>;
}

const root='/api/v1/documents';
type Entry={id:string;title:string;head:number;archived:boolean};
type Report={errors:string[];warnings:string[];count:number};
type Item={document_id:string;number:number;title:string;head:number;approved:boolean;content:Content;findings:Report;report?:Report;archived:boolean;tracker?:string;application_id?:string;history:{number:number;approved_at?:string;created_at:string;application_id?:string}[]};
type Job={id:string;job:{title:string;company:string;required:string[]};archived:boolean;saved:boolean};
type Task={id:string;status:string;resource:{id:string};error?:{message:string}};
const library=(signal:AbortSignal)=>apiFetch<Entry[]>(root,{signal});
const jobs=(signal:AbortSignal)=>apiFetch<Job[]>('/api/v1/jobs',{signal});
const panel='min-w-0 space-y-3 rounded-xl border border-charcoal-200 bg-white p-4 break-words';
const templates=['Classic','Modern Professional','Student and Technical'];
const post=(url:string,data?:unknown)=>apiFetch<Task>(url,{method:'POST',body:JSON.stringify(data)});
const label=(b:Block)=>b.key.endsWith('.description')?'Project description':b.key.includes('.bullet')?'Evidence bullet':b.section||b.key;

export function ResumeStudioPage(){
 const reduceMotion=useReducedMotion();
 const [params]=useSearchParams();
 const docs=useResource(library),options=useResource(jobs);
 const [job,setJob]=useState(params.get('job')??'');
 const [letter,setLetter]=useState(params.has('letter'));
 const [tone,setTone]=useState('Professional');
 const [length,setLength]=useState('Standard');
 const [ai,setAI]=useState(false);
 const [creationTemplate,setCreationTemplate]=useState(templates[0]);
 const [creating,setCreating]=useState<boolean>();
 const showCreate=creating??!docs.data?.length;
 const [item,show]=useState<Item>();const [generated,setGenerated]=useState(false);const generateSource=useRef<HTMLButtonElement>(null);
 const [proposal,suggest]=useState<{version:number;key:string;previous:string;suggestion?:string;execution:Execution}>();
 const [draft,set]=useState<Content>();
 const [error,fail]=useState('');
 const [selectedEvidence,setSelectedEvidence]=useState<string[]>([]);
 const [status,progress]=useState('');
 const [pdfPreview,setPdfPreview]=useState<{url:string;id:string;version:number}>();
 useEffect(()=>()=>{if(pdfPreview) URL.revokeObjectURL(pdfPreview.url)},[pdfPreview]);
 const [busy,lock]=useState(false);
 const dirty=!!item&&JSON.stringify(item.content)!==JSON.stringify(draft);
 const blocker=useBlocker(dirty);
 useEffect(()=>{
  if(blocker.state==='blocked'){
   if(window.confirm('Discard unsaved document edits?'))blocker.proceed();else blocker.reset();
  }
 },[blocker]);
 useEffect(()=>{
  function warn(e:BeforeUnloadEvent){e.preventDefault();e.returnValue=true}
  if(dirty)window.addEventListener('beforeunload',warn);
  return ()=>window.removeEventListener('beforeunload',warn)
 },[dirty]);
 const discard=()=>!dirty||window.confirm('Discard unsaved document edits?');
 async function run(fn:()=>Promise<void>){
  lock(true);fail('');progress('');
  try{await fn()}catch(e){fail(messageFor(e))}finally{lock(false);progress('')}
 }
 async function open(id:string,n?:number){
  const row=await apiFetch<Item>(root+'/'+id+(n?'?version='+n:''));
  suggest(undefined);setSelectedEvidence([]);show(row);set(row.content);setGenerated(false);setCreating(false)
 }
 async function generate(){
  if(!discard())return;setGenerated(false);
  let task=await post(root,{request_id:crypto.randomUUID(),kind:letter?'letter':'resume',job_id:job||null,gemini:ai,tone,length});
  for(let i=0;i<65&&['running','queued'].includes(task.status);i++){
   progress('Generation '+task.status);
   await new Promise(r=>setTimeout(r,1000));
   task=await apiFetch<Task>('/api/v1/tasks/'+task.id);
  }
  if(task.status!=='succeeded')throw new Error(task.error?.message??'Check the library before retrying.');
  docs.reload();await open(task.resource.id);if(!letter)set(previous=>previous?{...previous,template:creationTemplate,blocks:creationTemplate===templates[2]?order(previous.blocks,[...new Set(['','Education','Skills','Projects',...previous.blocks.map(b=>b.section)])]):previous.blocks}:previous);setGenerated(true)
 }
 async function action(name:string){
  if(!item||!draft)return;
  const url=root+'/'+item.document_id;
  if(name==='save')await apiFetch(url,{method:'PUT',body:JSON.stringify({version:item.head,template:draft.template,size:draft.size,changes:changes(draft.blocks),additions:draft.blocks.filter(b=>b.ref.supports&&!item.content.blocks.some(old=>old.key===b.key)).map(b=>({key:b.key,evidence:b.ref.supports}))})});
  else await post(url+'/'+name+'?version='+item.head+(name==='restore'?'&previous='+item.number:''));
  docs.reload();await open(item.document_id)
 }
 async function previewSavedPdf(){
  if(!item||dirty)return;
  const blob=await apiFetch<Blob>(root+'/'+item.document_id+'/preview.pdf?version='+item.number);
  setPdfPreview({url:URL.createObjectURL(blob),id:item.document_id,version:item.number})
 }
 async function download(fmt:string){
  if(!item)return;
  const blob=await apiFetch<Blob>(root+'/'+item.document_id+'/export/'+fmt+'?version='+item.number);
  const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='Nexora-'+item.content.kind+'-v'+item.number+'.'+fmt;
  a.click();setTimeout(()=>URL.revokeObjectURL(a.href),30000)
 }
 function addSupportedBullet(summary=false){
  if(!draft||!selectedEvidence.length)return;
  const sources=selectedEvidence.map(key=>draft.blocks.find(b=>b.key===key)).filter((b):b is Block=>!!b);
  if(!sources.length)return;
  const source=sources[0];
  const roots=sources.map(b=>b.key.split('.')[0]);
  const cross=new Set(roots).size>1;
  if(!cross&&sources.some(b=>!/(\.description|\.bullet\d+)$/.test(b.key))){fail('Select two different records for a combined source statement.');return;}
  if(summary&&!cross){fail('Select evidence from at least two records for a combined summary.');return;}
  const parent=cross?(summary?'summary-highlights':'highlights'):roots[0];
  const original=sources.map((b,i)=>{
   const heading=draft.blocks.find(candidate=>candidate.key===roots[i]);
   return (cross&&heading?(heading.key===b.key?b.section:heading.original)+' — ':'')+b.original.replace(/\.$/,'')+'.'
  }).join(' ');
  if(original.length>1000){fail('Select shorter evidence excerpts.');return;}
  const block:Block={...source,section:cross?(summary?'Summary':'Evidence highlights'):source.section,key:parent+'.bullet-custom-'+crypto.randomUUID(),text:original,original,
   visible:true,optional:true,decision:'pending',ref:{...source.ref,supports:sources.map(x=>x.key)}};
  set({...draft,blocks:[...draft.blocks,block]});
  setSelectedEvidence([])
 }
 function moveBullet(block:Block){
  if(!draft)return;
  const parent=block.key.split('.')[0];
  const index=draft.blocks.indexOf(block);
  const previous=draft.blocks.findLastIndex((b,i)=>i<index&&b.key.startsWith(parent+'.bullet'));
  if(previous<0)return;
  const blocks=[...draft.blocks];
  [blocks[index],blocks[previous]]=[blocks[previous],blocks[index]];
  set({...draft,blocks})
 }
 function moveEntry(block:Block){
  if(!draft)return;
  const root=(b:Block)=>b.key.split('.')[0];
  const keys=[...new Set(draft.blocks.filter(b=>b.section===block.section).map(root))];
  const index=keys.indexOf(root(block));
  if(index<1)return;
  [keys[index-1],keys[index]]=[keys[index],keys[index-1]];
  const ordered=keys.flatMap(key=>draft.blocks.filter(b=>b.section===block.section&&root(b)===key));
  let next=0;
  set({...draft,blocks:draft.blocks.map(b=>b.section===block.section?ordered[next++]:b)})
 }
 const selected=options.data?.find(j=>j.id===job);
 const sections=[...new Set(draft?.blocks.map(b=>b.section)??[])];
 const current=item?.number===item?.head;
 async function regenerate(b:Block){
  if(!item||dirty)return;
  const p=await apiFetch<NonNullable<typeof proposal>>(root+'/'+item.document_id+'/sections/regenerate',{method:'POST',body:JSON.stringify({key:b.key,version:item.number,gemini:ai})});
  if(matchesProposal(p,b,item.number))suggest(p);
 }
 function update(b:Block,patch:Partial<Block>){
  if(draft)set({...draft,blocks:draft.blocks.map(x=>x===b?{...x,...patch}:x)})
 }
 return <div className="studio-editor min-w-0 space-y-4 text-sm">
 <header className="executive-heading"><div><h2 className="text-2xl font-bold">Resume Studio</h2><p>Build and review your career documents.</p></div><button ref={generateSource} className="nx-primary" type="button" onClick={()=>setCreating(true)}><Plus size={17}/> New document</button></header>
 <div className={"studio-library-layout "+(item&&!showCreate?"studio-library-compact":"")}><details className="precision-studio-create" open={showCreate}><summary onClick={e=>{e.preventDefault();setCreating(!showCreate);}}>Create a document</summary><p className="text-sm">Choose the document and format. Generated wording uses your confirmed evidence.</p><div className="grid gap-3 sm:grid-cols-2"><label>Opportunity<select className={inputClass} value={job} onChange={e=>setJob(e.target.value)}><option value="">General resume</option>{options.data?.filter(j=>!j.archived).map(j=><option value={j.id} key={j.id}>{j.saved?'Saved · ':''}{j.job.title} at {j.job.company}</option>)}</select></label>
 <label>Document type<select className={inputClass} value={letter?'letter':'resume'} onChange={e=>setLetter(e.target.value==='letter')}><option value="resume">Resume</option><option value="letter">Cover letter</option></select></label></div>
 {!letter&&<fieldset><legend className="font-semibold">Template</legend><div className="studio-template-list">{templates.map(t=><button className="studio-template" key={t} type="button" aria-pressed={creationTemplate===t} onClick={()=>setCreationTemplate(t)}><span className="studio-template-page" aria-hidden="true"><i/><i/><i/><i/><i/><i/></span>{t}</button>)}</div></fieldset>}{letter&&<div className="grid sm:grid-cols-2 gap-3"><label>Tone<select className={inputClass} value={tone} onChange={e=>setTone(e.target.value)}>{['Professional','Formal','Concise','Enthusiastic'].map(t=><option key={t}>{t}</option>)}</select></label><label>Length<select className={inputClass} value={length} onChange={e=>setLength(e.target.value)}>{['Short','Standard','Extended'].map(t=><option key={t}>{t}</option>)}</select></label></div>}
 {selected&&<p>Required skills · {selected.job.required.join(', ')||'Review original listing'}</p>}
 <label className="block"><input type="checkbox" checked={ai} onChange={e=>setAI(e.target.checked)}/> Request <ProviderLabel/> rewriting with career evidence and job context. AI consent is required. Local alternatives are labelled.</label>
 <button className="nx-primary" type="button" disabled={busy||(letter&&!selected)||!!job&&!selected} onClick={()=>run(generate)}>Generate {letter?'cover letter':'resume'}</button>
 {status&&<p role="status">{busy&&<ThinkingOrb paused={reduceMotion} state="composing" size={20} aria-hidden="true"/>}{status}</p>}
 {options.error&&<RequestError message={messageFor(options.error)} retry={options.reload}/>}
 </details>
 <section className="precision-library"><h3 className="font-bold">Your documents</h3>
 {docs.data?.length===0&&<div className="studio-empty-library"><FileText size={29}/><strong>Your library is ready</strong><p>Create a resume or cover letter. Drafts and their versions will appear here.</p><Link to="/app/profile" className="underline">Review career evidence</Link></div>}
 {docs.loading&&<p role="status">Loading document library…</p>}
 {docs.error&&<RequestError message={messageFor(docs.error)} retry={docs.reload}/>}
 <div className="studio-doc-list">{docs.data?.map(d=><button type="button" aria-current={item?.document_id===d.id} disabled={busy} className="rounded border p-2 text-left break-all" key={d.id} onClick={()=>{if(discard())void run(()=>open(d.id))}}>{d.title} · v{d.head} {d.archived?'Archived':''}</button>)}</div></section></div>
 {error&&<RequestError message={error}/>}
 {item&&draft&&<>
{generated&&<GenerationNotice source={generateSource}/>}
 <section className={panel}><h3 className="font-bold">{item.title} · Version {item.number}</h3><Link className="underline" to={"/app/copilot?scope=resume&document="+item.document_id+"&version="+item.number}>Ask Copilot about this version</Link>
 <p>{draft.mode}{draft.model?' '+draft.model:''} · {dirty?'Unsaved edits':item.approved?'Approved':!current?'Historical version':item.findings.errors.length?'Review required':item.report?'Validated':'Draft'}</p>
 {draft.note&&<p>{draft.note}</p>}
 <div className="flex flex-wrap gap-2">
 {current&&!item.archived&&<>
 <Button disabled={busy||!dirty} onClick={()=>run(()=>action('save'))}>Save draft</Button>
 <Button disabled={busy||dirty||item.approved} onClick={()=>run(()=>action('validate'))}>Validate version</Button>
 {item.report&&!item.approved&&<Button disabled={busy||dirty||!!item.findings.errors.length||!!item.report.errors.length} onClick={()=>{if(window.confirm('I reviewed this exact version and its evidence. Approve for export?'))void run(()=>action('approve'))}}>Approve version</Button>}
 {downloadable(item.approved,dirty,item.head,item.number)&&<>
 {['pdf','docx'].map(fmt=><Button key={fmt} disabled={busy} onClick={()=>run(()=>download(fmt))}>Download {fmt.toUpperCase()}</Button>)}
 {draft.kind==='letter'&&<Button disabled={busy} onClick={()=>run(async()=>{await navigator.clipboard.writeText(draft.blocks.filter(b=>b.visible).map(b=>b.text).join('\n\n'))})}>Copy approved letter</Button>}
 {item.tracker&&!item.application_id&&<Button disabled={busy} onClick={()=>run(()=>action('attach'))}>Attach to tracker</Button>}
 {item.application_id&&<Link to={'/app/applications/'+item.application_id}>Attached to tracker</Link>}</>}
 </>}
 {!current&&!item.archived&&<Button disabled={busy} onClick={()=>run(()=>action('restore'))}>Restore as new version</Button>}
 {current&&<Button variant="outline" disabled={busy||dirty} onClick={()=>run(()=>action(item.archived?'unarchive':'archive'))}>{item.archived?'Unarchive':'Archive document'}</Button>}
 </div>
 <details><summary>Version history</summary>{item.history.map(v=><button className="block py-2 underline" key={v.number} disabled={busy} onClick={()=>{if(discard())void run(()=>open(item.document_id,v.number))}}>Version {v.number} · {new Date(v.created_at).toLocaleString()} {v.approved_at?'Approved at review':''} {v.application_id?'Attached':''}</button>)}</details>
 </section>
 <SplitWorkspace name="studio" initial={43}>
 <div className="space-y-4 min-w-0">
 <section className={panel}><h3 className="font-bold">Evidence review</h3><p>Resume quality checks · single-column layout, evidence, length and contact details</p>
 {dirty?<p>Save changes to check evidence. Final export is locked.</p>:<>
 {item.findings.errors.map(x=><p key={x} className="text-red-800">{x}</p>)}
 {item.findings.warnings.map(x=><p key={x}>{x}</p>)}
 <p>{item.findings.count} visible entries · {item.findings.errors.length} blocking findings</p></>}
 {draft.missing.length>0&&<p>Not evidenced · {draft.missing.join(', ')}</p>}
 <p>Save first to regenerate one entry. Review wording and save accepted changes as a new version. New claims must first be confirmed in your career profile.</p></section>
 <div className={panel}>
 <Button disabled={busy||dirty} onClick={()=>run(previewSavedPdf)}>Render saved PDF preview</Button>
 {pdfPreview&&pdfPreview.id===item.document_id&&pdfPreview.version===item.number&&!dirty&&
 <a className="ml-3 underline" href={pdfPreview.url} target="_blank" rel="noopener noreferrer">Open rendered PDF preview</a>}
 </div>
 <fieldset disabled={!current||busy||item.archived} className={panel}><nav aria-label="Document outline" className="studio-outline">{sections.map((section,index)=><button type="button" key={section} onClick={()=>document.getElementById(`studio-section-${index}`)?.scrollIntoView({block:"start"})}>{section||"Main content"}</button>)}</nav>
 <label>Template<select className={inputClass} value={draft.template} onChange={e=>{
 const template=e.target.value;
 set({...draft,template,blocks:template===templates[2]?order(draft.blocks,['','Education','Skills','Projects',...sections]):draft.blocks})
 }}>{templates.map(t=><option key={t}>{t}</option>)}</select></label>
 <label>Font size<select className={inputClass} value={draft.size} onChange={e=>set({...draft,size:Number(e.target.value)})}>{[10,11,12].map(s=><option key={s}>{s}</option>)}</select></label>
 {draft.kind==='resume'&&<div>
 <p>Select confirmed wording from career records. Combined summaries and bullets preserve each source's attribution. <Link className="underline" to="/app/profile">Confirm new evidence in Career profile</Link>.</p>
 <Button type="button" disabled={!selectedEvidence.length} onClick={()=>addSupportedBullet()}>Add supported bullet</Button><Button type="button" variant="outline" disabled={selectedEvidence.length<2} onClick={()=>addSupportedBullet(true)}>Add combined summary</Button>
 </div>}
 {sections.map((section,i)=><div key={section} id={`studio-section-${i}`} className="studio-editor-section space-y-3">
 <div className="flex flex-wrap items-center gap-2"><strong>{section||'Main content'}</strong>
 {section&&i>1&&<button type="button" className="underline" onClick={()=>{const seq=[...sections];seq.splice(i,1);seq.splice(i-1,0,section);set({...draft,blocks:order(draft.blocks,seq)})}}>Move {section} up</button>}
 {section&&<button type="button" className="underline" onClick={()=>{const visible=!draft.blocks.some(b=>b.section===section&&b.visible);set({...draft,blocks:draft.blocks.map(b=>b.section===section?{...b,visible}:b)})}}>{draft.blocks.some(b=>b.section===section&&b.visible)?'Hide':'Show'} {section}</button>}</div>
 {draft.blocks.filter(b=>b.section===section).map(b=><div key={b.key} data-block-key={b.key} className="space-y-2 border-t pt-2">
 <label>{label(b)}<textarea rows={2} className={inputClass} value={b.text} maxLength={3000} onChange={e=>update(b,{text:e.target.value,decision:'pending'})}/></label>
 {draft.kind==='resume'&&b.ref.id&&(/\.description$|\.bullet\d+$|\.tools$/.test(b.key)||!b.key.includes('.'))&&<label className="block">
 <input type="checkbox" checked={selectedEvidence.includes(b.key)}
 disabled={selectedEvidence.length>=4&&!selectedEvidence.includes(b.key)}
 onChange={e=>setSelectedEvidence(previous=>e.target.checked?[...previous,b.key]:previous.filter(key=>key!==b.key))}/>
 Use as evidence for a new bullet</label>}
 {b.key.includes('.bullet')&&<button type="button" className="underline" onClick={()=>moveBullet(b)}>Move bullet up</button>}
 <details><summary>Source evidence · {b.ref.source}</summary><p>{b.original}</p><p>{b.ref.type} {b.ref.revision&&'revision '+b.ref.revision}</p><p>{b.ref.excerpt}</p></details>
 <div className="flex flex-wrap gap-3"><button type="button" className="underline" onClick={()=>update(b,{visible:true,decision:'accepted'})}>Accept</button>
 {b.optional&&<button type="button" className="underline" onClick={()=>update(b,{visible:false,decision:'rejected'})}>Reject</button>}
 {section&&!b.key.includes('.')&&draft.blocks.find(x=>x.section===section)?.key!==b.key&&
 <button type="button" className="underline" onClick={()=>moveEntry(b)}>Move entry up</button>}
 <button type="button" className="underline" onClick={()=>update(b,{text:b.original,visible:true,decision:'pending'})}>Reset text</button>
 {b.visible&&(b.key==='summary'||b.key.endsWith('.description')||b.key.includes('.bullet')||(draft.kind==='letter'&&!['signature','name','contact','greeting'].includes(b.key)))&&<button type="button" className="underline" disabled={dirty} onClick={()=>run(()=>regenerate(b))}>Regenerate</button>}
 {proposal?.key===b.key&&<div className="w-full space-y-2 rounded-lg bg-slate-50 p-3">
 <strong>{proposal.execution.actual} · {proposal.execution.reason??'Review suggestion'}</strong>
 <p>Previous · {proposal.previous}</p><p>Suggestion · {proposal.suggestion??'No other supported wording available.'}</p>
 {proposal.suggestion&&<Button size="sm" type="button" disabled={dirty||b.text!==proposal.previous} onClick={()=>{update(b,{text:proposal.suggestion,decision:'accepted'});suggest(undefined)}}>Accept suggestion</Button>}
 <Button size="sm" variant="outline" type="button" onClick={()=>suggest(undefined)}>Reject suggestion</Button></div>}
 <span>{b.visible?b.decision:'Hidden'}</span></div></div>)}</div>)}
 </fieldset></div>
 <section className="min-w-0 space-y-2 xl:sticky xl:top-4"><h3 className="font-bold">Live preview · A4</h3>
 <article aria-label="Document preview" className={'bg-white border rounded shadow-sm min-h-[580px] p-6 sm:p-10 break-words space-y-2 '+(draft.template===templates[0]?'font-serif':'font-sans')} style={{fontSize:draft.size+'pt'}}>
 {sections.map(s=>draft.blocks.some(b=>b.section===s&&b.visible)&&<div key={s} className="space-y-2">
 {s&&<h4 className="font-bold border-b pt-3" style={{color:['#202735','#115c69','#24498b'][templates.indexOf(draft.template)]}}>{draft.template===templates[1]?s:s.toUpperCase()}</h4>}
 {draft.blocks.filter(b=>b.section===s&&b.visible).map(b=><p key={b.key} className={b.key==='name'?'text-2xl font-bold':''}>{b.key.includes('.bullet')?'• ':''}{b.text}</p>)}</div>)}</article>
 <small>Page breaks and font metrics may differ in the exported files.</small></section></SplitWorkspace></>}
 </div>
}
