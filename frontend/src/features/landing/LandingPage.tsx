import {lazy,Suspense} from 'react';
import { ArrowRight, Briefcase, FileCheck, Compass, House, LogIn } from 'lucide-react';
import { Link } from 'react-router-dom';
import { MetalFx } from 'metal-fx';
import {useReducedMotion} from '../../lib/useReducedMotion';
import { Brand } from '../../components/ui/Brand';
import { TextDecode } from '../../components/ui/text-decode';
import { TubelightNavbar } from '../../components/ui/tubelight-navbar';
const MeteorGrid=lazy(()=>import('../../components/ui/meteor-grid-background'));
export function LandingPage(){
 const reduce=useReducedMotion();
 return <div className="nx-public precision-public">
 <header className="public-header"><Brand/><TubelightNavbar items={[{name:'Home',path:'/',icon:House},{name:'Opportunities',path:'/jobs',icon:Briefcase},{name:'Sign in',path:'/login',icon:LogIn}]}/><Link className="precision-signup" to="/signup">Create account <ArrowRight size={16}/></Link></header>
 <main>
 <section className="precision-hero"><Suspense fallback={<div className="meteor-fallback"/>}><MeteorGrid/></Suspense><div className="precision-hero-shade"/><div className="precision-hero-content"><h1>Make your next<br/>move <em><TextDecode text="count."/></em></h1><p>Turn your experience into evidence, find the right opportunities and prepare for every step of your career.</p><div className="hero-actions"><Link className="precision-cta" to="/signup"><span className="cta-metal" aria-hidden="true"><MetalFx preset="silver" strength={.22} paused={!!reduce}><span/></MetalFx></span><span>Get started</span><ArrowRight size={18}/></Link><Link className="precision-secondary" to="/login">Sign in</Link></div></div><div className="precision-hero-footer"><span>Evidence. Opportunity. Preparation.</span><a href="#capabilities">Explore the workspace <ArrowRight size={15}/></a></div></section>
 <section className="precision-showcase" id="capabilities"><div><p className="eyebrow">Nexora workspace</p><h2>Clarity at every stage.</h2></div><div className="precision-capabilities">{[{icon:FileCheck,title:'Build your evidence',text:'Review your resume and confirm the experience behind every claim.'},{icon:Briefcase,title:'Find relevant opportunities',text:'Compare requirements and track your actual applications.'},{icon:Compass,title:'Prepare for what comes next',text:'Practice interviews and follow a personalized learning roadmap.'}].map(({icon:Icon,title,text})=><article key={title}><Icon size={24}/><h3>{title}</h3><p>{text}</p></article>)}</div><figure><img src="/images/phase92-product-preview.png" alt="Nexora career workspace showing applications, upcoming events and roadmap progress" loading="lazy" width={1280} height={900}/><figcaption>Actual application screenshot with synthetic demonstration records.</figcaption></figure></section>
 <section className="public-privacy"><h2>Your career, your decisions.</h2><p>Review suggestions and approve changes before they are applied. Control external AI processing in your settings.</p><Link to="/signup" className="nx-primary">Create your workspace <ArrowRight size={16}/></Link></section>
 </main><footer className="public-header"><Brand/><span>© 2026 Nexora</span><Link to="/login">Sign in</Link></footer>
 </div>;
}

