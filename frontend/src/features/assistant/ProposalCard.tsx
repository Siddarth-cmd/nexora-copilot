import { useState } from 'react';
import { Link } from 'react-router-dom';
import { Button } from '../../components/common/UIComponents';
import { proposalAction, type Proposal } from '../../lib/copilot';
import { RequestError } from '../workspace/WorkspaceUI';
import { messageFor } from '../workspace/forms';

export function ProposalCard({initial,onChange}:{initial:Proposal;onChange:(p:Proposal)=>void}) {
  const [value,setValue]=useState(initial);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  async function act(action:'confirm'|'cancel') {
    setBusy(true);setError('');
    try{const p=await proposalAction(value.id,action);setValue(p);onChange(p);}
    catch(e){setError(messageFor(e));}finally{setBusy(false);}
  }
  const p=value.payload;
  return <div className="border border-steel-200 rounded-lg p-3 space-y-2 text-sm">
    <p className="font-bold">{p.label} · {value.status}</p><p>{p.target}</p>
    {p.topic&&<p>Topic / role: {p.topic}</p>}{p.time&&<p>Proposed time: {p.time} {p.timezone}</p>}{p.due&&<p>Reminder date: {p.due}</p>}{p.title&&<p>Title: {p.title}</p>}
    {p.activity&&<p>Study activity: {p.activity.topic}, {p.activity.hours} estimated hours</p>}
    {p.roles&&<p>Career roles: {p.roles.join(', ')}</p>}
    {p.plan&&<div className="space-y-2"><p className="font-semibold">{p.plan.title} · {p.plan.remaining_hours} estimated hours · {p.plan.estimated_weeks} weeks</p>
      {p.plan.deadline_warning&&<p className="text-amber-800">Estimated work exceeds declared time before your target date.</p>}
      {p.plan.ai_focus&&<p>AI-selected focus: {p.plan.ai_focus} · {p.plan.execution?.actual}</p>}
      <p>Added: {p.plan.changes.added.join(', ')||'None'}<br/>Archived: {p.plan.changes.archived.join(', ')||'None'}<br/>Completed preserved: {p.plan.changes.completed_preserved.join(', ')||'None'}</p>
      <details open><summary>Proposed activities</summary><ul className="list-disc pl-5">{p.plan.activities.map(a=><li key={a.id}>{a.topic} · week {a.week} · {a.hours} h · {a.status}</li>)}</ul></details></div>}
    {error&&<RequestError message={error}/>}
    {value.status==='proposed'&&<div className="flex flex-wrap gap-2"><Button disabled={busy} type="button" onClick={()=>void act('confirm')}>Confirm exact action</Button><Button disabled={busy} type="button" variant="outline" onClick={()=>void act('cancel')}>Reject proposal</Button></div>}
    {value.result?.reason&&<p role="status">{value.result.reason}</p>}{value.result?.path&&<Link className="underline" to={value.result.path}>Open confirmed result</Link>}
  </div>;
}

