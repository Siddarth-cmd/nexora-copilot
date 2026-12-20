import {AppearanceControl} from '../../components/ui/AppearanceControl';
import {useState,type FormEvent} from 'react';
import {apiFetch} from '../../lib/api';
import type {StudentSettings} from '../../lib/studentSettings';
import {Button} from '../../components/common/UIComponents';
import {messageFor} from './forms';
import {useResource} from './useResource';
import {RequestError} from './WorkspaceUI';

export type Execution={actual:string;reason?:string;outcome:string;model?:string;duration_ms?:number;usage?:{total_token_count?:number}};
type Status={preferences:StudentSettings;provider:string;consent_type?:string;minute_limit:number;enabled:boolean;configured:boolean;model?:string;consent:boolean;state:string;last_success?:string;limit:number;latest?:Execution};
const load=(signal:AbortSignal)=>apiFetch<Status>('/api/v1/ai/status',{signal});
export function ProviderLabel(){
 const {data}=useResource(load);
 return <>{data?.provider==="Deterministic"?"local":data?.provider??"AI"}</>
}
export function AISettings(){
 const {data,error,reload,loading}=useResource(load);
 const [busy,setBusy]=useState(false);
 const [feedback,setFeedback]=useState('');
 async function request(check:boolean){
  if(!data)return;
  setBusy(true);setFeedback('');
  try{
   if(check){
    const m=await apiFetch<Execution>('/api/v1/ai/check',{method:'POST'});
    setFeedback(m.outcome==='success'?'Connectivity verified':m.reason??'Check unsuccessful');
   }else{
    await apiFetch('/api/v1/profile/me/consents/'+data.consent_type,{method:'PUT',body:JSON.stringify({granted:!data.consent})});
    setFeedback(data.consent?'Consent withdrawn':'Consent granted');
   }
   reload()
  }catch(e){setFeedback(messageFor(e))}finally{setBusy(false)}
 }
 async function savePreferences(e:FormEvent<HTMLFormElement>){
  e.preventDefault();setBusy(true);setFeedback('');
  const f=new FormData(e.currentTarget);
  try{
   await apiFetch('/api/v1/ai/preferences',{method:'PUT',body:JSON.stringify({provider:f.get('provider'),timezone:f.get('timezone'),interview_difficulty:f.get('difficulty'),interview_feedback:f.get('feedback'),show_notifications:f.has('notifications')})});
   setFeedback('Settings saved');reload();
  }catch(e){setFeedback(messageFor(e))}finally{setBusy(false)}
 }
 return <section className="desk settings93 space-y-5 text-sm">
 <h2 className="text-2xl font-bold">Settings</h2><div className="border-b pb-4"><h3 className="font-semibold mb-2">Appearance</h3><AppearanceControl label="Workspace appearance"/></div>
 {error&&<RequestError message={messageFor(error)} retry={reload}/>}
 {loading&&<p>Checking configuration…</p>}
 {data&&<>
 <h3>Workspace preferences</h3><form key={JSON.stringify(data.preferences)} onSubmit={savePreferences} className="grid gap-3 sm:grid-cols-2 ">
  <label>AI provider<select name="provider" defaultValue={data.preferences.provider} className="block w-full border rounded p-2"><option value="default">Workspace default</option><option value="groq">Groq</option><option value="gemini">Gemini</option><option value="deterministic">Local deterministic</option></select></label>
  <label>Timezone<input name="timezone" required defaultValue={data.preferences.timezone} className="block w-full border rounded p-2"/></label>
  <h4 className="sm:col-span-2 font-semibold">Interview defaults</h4>
  <label>Interview difficulty<select name="difficulty" defaultValue={data.preferences.interview_difficulty} className="block w-full border rounded p-2"><option>beginner</option><option>intermediate</option><option>advanced</option></select></label>
  <label>Interview feedback<select name="feedback" defaultValue={data.preferences.interview_feedback} className="block w-full border rounded p-2"><option>practice</option><option>simulation</option></select></label>
  <label><input name="notifications" type="checkbox" defaultChecked={data.preferences.show_notifications}/> Show dashboard notifications</label>
  <Button type="submit" disabled={busy}>Save settings</Button>
 </form>
 <div className="provider93 space-y-2">
 <h3 className="text-lg font-bold">{data.provider} · {data.state}</h3>
 <p>External processing {data.enabled?'enabled':'disabled'} · {data.configured?'Configured':'Not configured'}</p>
 <details><summary>Provider diagnostics</summary><p>Model · {data.model??'Unavailable'}<br/>Last success · {data.last_success?new Date(data.last_success).toLocaleString():'None recorded'}</p>
 <p>Modes · Local deterministic{data.configured?" and "+data.provider+" assistance":""}</p>
 <p>Operation limits · {data.limit} per day · {data.minute_limit} per minute · Last reported tokens · {data.latest?.usage?.total_token_count??'Unknown'}</p>
 </details></div>
 {data.state==='Configured'&&<p>No successful connection verified yet.</p>}
 {data.latest?.reason&&<p>Last operation · {data.latest.reason}</p>}
 {data.consent_type?<><h3 className="font-bold">External processing consent for {data.provider}</h3>
 <p>When you request assistance, Nexora may send resume lines, job descriptions, career evidence and selected paragraphs to {data.provider==="Groq"?"Groq":"Google Gemini"} for extraction or rewriting. Contact fields are excluded where possible. Text can still contain personal details.</p>
 <p>The provider may retain or review content. Use synthetic data only on unpaid services. Do not send confidential data. Only enable where authorized for adults. Check project billing before use.</p>
 <p>Withdrawal blocks future requests and discards in-flight responses. It cannot recall information already sent. Local deterministic tools remain available.</p>
 <div className="flex flex-wrap gap-3"><Button disabled={busy||loading} onClick={()=>request(false)}>{data.consent?'Withdraw AI consent':'Grant AI consent'}</Button>
 <Button variant="outline" disabled={busy||loading||!data.consent||!data.configured} onClick={()=>request(true)}>Check {data.provider} connection</Button></div>
 <p>The connection check uses a synthetic arithmetic prompt. Consent is separate for each provider. Nexora never switches providers after an error.</p></>:<p>Local processing only. No external requests.</p>}</>}
 <p className="feedback93" role="status">{feedback}</p></section>
}
