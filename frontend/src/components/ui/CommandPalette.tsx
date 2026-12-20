import {useEffect,useRef,useState} from 'react';
import {useNavigate} from 'react-router-dom';
import {Search} from 'lucide-react';
import {listConversations,getRoadmaps} from "../../lib/copilot";
import {apiFetch} from '../../lib/api';
import type {Row} from '../../features/workspace/jobFilters';
import {getAnalytics} from '../../lib/applicationWorkflow';
import {navigation} from '../layout/navigation';
type Result={name:string;path:string;category:string};
export function CommandPalette(){
 const [open,setOpen]=useState(false),[query,setQuery]=useState(''),[active,setActive]=useState(0),[records,setRecords]=useState<Result[]>([]);
 const dialog=useRef<HTMLDialogElement>(null),trigger=useRef<HTMLButtonElement>(null);
 const navigate=useNavigate();
 const wasOpen=useRef(false);
 useEffect(()=>{
  function onKey(e:KeyboardEvent){if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){e.preventDefault();setOpen(v=>!v);}}
  window.addEventListener('keydown',onKey);return ()=>window.removeEventListener('keydown',onKey);
 },[]);
 useEffect(()=>{
  const node=dialog.current;if(!node){if(wasOpen.current&&!open){wasOpen.current=false;trigger.current?.focus();}return;}
  if(open){wasOpen.current=true;if(!node.open)node.showModal();const controller=new AbortController();Promise.allSettled([getAnalytics(controller.signal),listConversations('',false,controller.signal),getRoadmaps(controller.signal),apiFetch<Row[]>('/api/v1/jobs',{signal:controller.signal})]).then(([apps,conversations,plans,jobs])=>{if(controller.signal.aborted)return;setRecords([...(apps.status==='fulfilled'?apps.value.applications.filter(a=>!a.archived).map(a=>({name:a.role+' · '+a.company,path:'/app/applications/'+a.id,category:'Application'})):[]),...(conversations.status==='fulfilled'?conversations.value.map(c=>({name:c.title,path:'/app/copilot?conversation='+c.id,category:'Conversation'})):[]),...(plans.status==='fulfilled'?plans.value.flatMap(p=>p.activities.filter(a=>a.status!=='archived').map(a=>({name:a.topic,path:'/app/roadmap?plan='+p.id,category:'Roadmap'}))):[]),...(jobs.status==='fulfilled'?jobs.value.filter(j=>j.saved&&!j.archived).map(j=>({name:String(j.job.title)+' · '+String(j.job.company),path:'/app/jobs/'+j.id,category:'Saved opportunity'})):[])]);});return ()=>controller.abort();}
  if(node.open){node.close();trigger.current?.focus();}
 },[open]);
 const results=[...navigation.map(n=>({name:n.name,path:n.path,category:'Navigate'})),...records].filter(r=>r.name.toLowerCase().includes(query.toLowerCase())).slice(0,15);
 function choose(path:string){dialog.current?.close();setOpen(false);setQuery('');setActive(0);navigate(path);}
 return <><button ref={trigger} className="command-trigger" aria-keyshortcuts="Control+K Meta+K" type="button" onClick={()=>setOpen(true)}><Search size={17}/><span>Search workspace</span><kbd aria-hidden="true">Ctrl K</kbd></button>{open&&<dialog ref={dialog} className="command-dialog" aria-label="Search workspace" onCancel={()=>setOpen(false)} onClick={e=>{if(e.target===dialog.current)setOpen(false);}}><div className="command-content"><label htmlFor="command-search">Search your workspace</label><input id="command-search" autoFocus value={query} onChange={e=>{setQuery(e.target.value);setActive(0);}} onKeyDown={e=>{if(e.key==='ArrowDown'){e.preventDefault();setActive(i=>Math.min(i+1,results.length-1));}if(e.key==='ArrowUp'){e.preventDefault();setActive(i=>Math.max(0,i-1));}if(e.key==='Enter'&&results[active]){e.preventDefault();choose(results[active].path);}}} placeholder="Find a page or application"/><ul>{results.map((r,i)=><li key={r.path+r.name}><button type="button" className={active===i?'selected':''} onClick={()=>choose(r.path)}>{r.name}<small>{r.category}</small></button></li>)}</ul>{!results.length&&<p>No matching records.</p>}<button type="button" onClick={()=>setOpen(false)}>Close</button></div></dialog>}</>;
}










