import {inApplicationPeriod} from '../../lib/designUtils';
import {useState} from 'react';
import {Link} from 'react-router-dom';
import {ArrowUpRight, CalendarDays, ChevronRight, FileText, Compass, Briefcase, UserRound} from 'lucide-react';
import { CareerActionCentre } from './CareerActionCentre';
import { CareerNotifications } from './CareerOperations';
import { JobStats } from './Opportunities';
import { Coverage } from './StudentProfilePage';
import { loadWorkspace } from '../../lib/workspaceApi';
import { getAnalytics,getCalendar } from '../../lib/applicationWorkflow';
import { getRoadmaps } from '../../lib/copilot';
import { messageFor } from './forms';
import { useResource } from './useResource';
import { RequestError } from './WorkspaceUI';

export function StudentDashboard(){
 const profile=useResource(loadWorkspace), analytics=useResource(getAnalytics),calendar=useResource(getCalendar),roadmaps=useResource(getRoadmaps);
 const [period,setPeriod]=useState('all'),[stage,setStage]=useState('');
 const [now]=useState(Date.now);
 const rows=analytics.data?.applications.filter(a=>!a.archived&&inApplicationPeriod(a.updated_at,period,now))??[];
 const stages=Array.from(new Set(rows.map(a=>a.stage)));
 const filtered=rows.filter(a=>!stage||a.stage===stage).sort((a,b)=>b.updated_at.localeCompare(a.updated_at));
 const plan=roadmaps.data?.find(p=>p.status==="active");
 const activities=plan?.activities.filter(a=>a.status!=="archived")??[];
 const completed=activities.filter(a=>a.status==="completed").length;
 const events=calendar.data?.filter(e=>e.status==='scheduled'&&Date.parse(e.start)>=now).sort((a,b)=>a.start.localeCompare(b.start)).slice(0,5)??[];
 return <div className="executive-dashboard">
 <header className="executive-heading"><div><p className="eyebrow">Career workspace / Overview</p><h2>Command centre</h2><p>{profile.data?.profile.full_name ? 'Welcome, '+profile.data.profile.full_name : 'Your placement workspace'}</p></div><Link className="nx-primary" to="/app/copilot">Ask Copilot <ArrowUpRight size={17}/></Link></header>
 {analytics.data&&analytics.data.applications.filter(a=>!a.archived).length===0&&<section className="precision-start"><div><p className="eyebrow">Your next steps</p><h3>Build your career foundation.</h3><p>Start with your resume, then build a profile and plan your search.</p>{profile.data&&<div className="setup-progress"><span>Profile completeness</span><strong>{profile.data.completeness.percentage}%</strong><div className="roadmap-meter" role="progressbar" aria-label="Profile setup progress" aria-valuenow={profile.data.completeness.percentage} aria-valuemin={0} aria-valuemax={100}><span style={{width:`${profile.data.completeness.percentage}%`}}/></div></div>}<Link className="nx-primary" to="/app/resume">Import resume <ArrowUpRight size={15}/></Link></div><div className="precision-start-list">{[{title:'Import your resume',desc:'Review extracted facts and confirm what is accurate.',path:'/app/resume',icon:FileText},{title:'Set a career goal',desc:'Choose target roles and a weekly learning plan.',path:'/app/roadmap',icon:Compass},{title:'Find opportunities',desc:'Browse or enter a relevant role.',path:'/app/jobs',icon:Briefcase},{title:'Complete your profile',desc:'Keep your background and skills current.',path:'/app/profile',icon:UserRound}].map(({title,desc,path,icon:Icon})=><Link key={path} to={path}><span className="start-icon"><Icon size={19}/></span><span><strong>{title}</strong><small>{desc}</small></span><ArrowUpRight size={17}/></Link>)}</div></section>}
 {(!analytics.data||analytics.data.applications.some(a=>!a.archived))&&<> <div className="executive-metrics"><div><span>Tracked applications</span><strong>{analytics.data?rows.length:'—'}</strong></div><div><span>Interview stage</span><strong>{analytics.data?rows.filter(a=>a.stage==='Interview').length:'—'}</strong></div><div><span>Approved packages</span><strong>{analytics.data?rows.filter(a=>a.approval).length:'—'}</strong></div><div><span>Recorded submissions</span><strong>{analytics.data?rows.filter(a=>a.submitted).length:'—'}</strong></div></div>
 <div className="executive-grid"><section className="executive-panel pipeline"><div className="section-title"><div><h3>Application pipeline</h3><p>Active records by current stage</p></div><label>Updated <select aria-label="Application time period" value={period} onChange={e=>{setPeriod(e.target.value);setStage('');}}><option value="all">All time</option><option value="7">Last 7 days</option><option value="30">Last 30 days</option><option value="90">Last 90 days</option></select></label></div>
 {analytics.loading&&<p role="status">Loading applications…</p>}{analytics.error&&<RequestError message={messageFor(analytics.error)} retry={analytics.reload}/>}
 {analytics.data&&<><div className="pipeline-stages"><button aria-pressed={!stage} onClick={()=>setStage('')}>All <b>{rows.length}</b></button>{stages.map(s=><button key={s} aria-pressed={stage===s} onClick={()=>setStage(s)}><span>{s}</span><b>{rows.filter(a=>a.stage===s).length}</b></button>)}</div><div className="pipeline-bar" aria-hidden="true">{stages.map((s,i)=><span key={s} style={{flex:rows.filter(a=>a.stage===s).length,opacity:1-i/(stages.length+2)}}/>)}</div>
 <h4>Recent applications</h4>{!filtered.length?<p className="empty-note">Your tracked applications will appear here.</p>:<div className="table-scroll"><table><thead><tr><th>Role / company</th><th>Stage</th><th>Compatibility</th><th>Updated</th></tr></thead><tbody>{filtered.slice(0,8).map(a=><tr key={a.id}><td><Link to={'/app/applications/'+a.id}>{a.role}<small>{a.company}</small></Link></td><td>{a.stage}</td><td>{a.compatibility??'Not reviewed'}</td><td>{new Date(a.updated_at).toLocaleDateString()}</td></tr>)}</tbody></table></div>}</>}
 <Link className="section-link" to="/app/applications">Open application tracker <ChevronRight size={16}/></Link></section>
 <section className="executive-panel agenda"><div className="section-title"><div><h3>Upcoming agenda</h3><p>Interviews and career events</p></div><CalendarDays size={20}/></div>{calendar.loading&&<p role="status">Loading calendar…</p>}{calendar.error&&<RequestError message={messageFor(calendar.error)} retry={calendar.reload}/>}
 {calendar.data&&events.length===0&&<p className="empty-note">No upcoming scheduled events.</p>}{events.map(e=><div className="agenda-row" key={e.id}><time>{new Date(e.start).toLocaleDateString(undefined,{month:'short',day:'numeric'})}</time><div><strong>{e.title}</strong><small>{e.kind} · {e.timezone}</small></div></div>)}<Link to="/app/calendar" className="section-link">Open calendar <ChevronRight size={16}/></Link>
 <div className="agenda-roadmap"><h3>Learning roadmap</h3>{roadmaps.loading&&<p>Loading roadmap…</p>}{roadmaps.error&&<RequestError message={messageFor(roadmaps.error)} retry={roadmaps.reload}/>}{plan&&<div className="mt-3"><p className="text-sm font-semibold">{plan.title}</p><div className="roadmap-meter" role="progressbar" aria-label="Completed learning activities" aria-valuenow={completed} aria-valuemin={0} aria-valuemax={Math.max(1,activities.length)}><span style={{width:`${completed/Math.max(1,activities.length)*100}%`}}/></div><p className="text-xs">{completed} of {activities.length} activities completed</p></div>}<Link to="/app/roadmap" className="section-link">Open personalized roadmap <ChevronRight size={16}/></Link></div></section></div>
 </>}<div className="executive-secondary"><CareerActionCentre showMetrics={false}/><JobStats/></div><div id="notifications"><CareerNotifications/></div>{profile.data&&<Coverage view={profile.data}/>}
 {profile.error&&<RequestError message={messageFor(profile.error)} retry={profile.reload}/>}<div className="executive-links"><Link to="/app/profile">Edit career profile <ArrowUpRight size={15}/></Link><Link to="/app/resume">Upload a resume or review facts <ArrowUpRight size={15}/></Link></div>
 </div>;
}




