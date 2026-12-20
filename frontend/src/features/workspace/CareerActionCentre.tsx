import {Link} from 'react-router-dom';
import {Button,Panel,PanelBody,PanelHeader} from '../../components/common/UIComponents';
import {dismissAction,getActionCentre} from '../../lib/copilot';
import {useResource} from './useResource';
import {RequestError} from './WorkspaceUI';
import {messageFor} from './forms';
import {useState} from 'react';

export function CareerActionCentre({showMetrics=true}:{showMetrics?:boolean}){
 const resource=useResource(getActionCentre);
 const [error,setError]=useState('');
 const [dismissed,setDismissed]=useState(false);
 return <Panel><PanelHeader title="Career action centre"/><PanelBody className="space-y-3">
  {(error||resource.error)&&<RequestError message={error||messageFor(resource.error)} retry={resource.reload}/>}
  {resource.data&&<>{showMetrics&&<><div className="readiness-grid grid grid-cols-2 md:grid-cols-3 gap-2">{Object.entries(resource.data.readiness).map(([label,value])=><div key={label} className="readiness-item p-2"><p className="text-xs">{label.replaceAll('_',' ')}</p><b>{value}</b></div>)}</div>
   <p className="text-xs">Separate indicators from recorded evidence and completed preparation.</p></>}
   <label className="text-sm"><input type="checkbox" checked={dismissed} onChange={e=>setDismissed(e.target.checked)}/> Show dismissed actions</label>
   {resource.data.actions.filter(a=>dismissed||!a.dismissed).map(a=><div key={a.key} className="flex flex-wrap items-center gap-2 border-b py-2 text-sm"><Link className="underline flex-1" to={a.path}>{a.label}</Link><span>Priority {a.priority}</span><Button variant="outline" onClick={()=>void dismissAction(a.key,!a.dismissed).then(resource.reload).catch(e=>setError(messageFor(e)))}>{a.dismissed?'Restore':'Dismiss'}</Button></div>)}
  </>}
  <div className="flex gap-3"><Link className="underline" to="/app/copilot">Open Copilot</Link><Link className="underline" to="/app/roadmap">Open roadmap</Link></div>
 </PanelBody></Panel>;
}



