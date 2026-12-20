import {useEffect,useRef,useState} from 'react';
import {motion} from 'motion/react';
import {useReducedMotion} from '../../lib/useReducedMotion';
import './fold-send.css';
const folds=[
 ['M4 12 Q2 11 4 10.4 L26 3.8 Q29 3 28 6 L21 28 Q20.4 30 19.3 28 L14 18 Q13.8 17.5 13.2 17.2 Z','M4 11 Q2 10 4 10 L28 9 Q30 9 28 11 L9 23 Q7 24 8 22 L12 16 Q12.5 15 11 14.5 Z','M4 9 Q2 7 5 7.4 L29 11 Q31 11.4 29 13 L9 27 Q7 28 8 26 L11 16 Q11.2 15.4 10.5 15 Z'],
 ['M14 18 L27.5 4.5','M12 15 L28 10','M11 15.5 L29 12'],
 ['M14 18 L14 18 L14 18','M12 15 L9 22 L15 18','M11 15.5 L16 22 L17 14.5']
];
type Stage='ready'|'fold'|'wait'|'fly'|'done'|'error';
export default function FoldSend({onSend,disabled=false,label='Send message'}:{onSend:()=>Promise<void>;disabled?:boolean;label?:string}){
 const reduce=useReducedMotion(),[stage,setStage]=useState<Stage>('ready');
 const lock=useRef(false),version=useRef(0),timer=useRef<ReturnType<typeof setTimeout>|undefined>(undefined);
 useEffect(()=>()=>{version.current++;clearTimeout(timer.current);},[]);
 const pending=['fold','wait','fly'].includes(stage);
 async function send(){
  if(disabled||lock.current)return;
  lock.current=true;const token=++version.current;setStage('fold');
  const delay=(ms:number)=>new Promise<void>(resolve=>{timer.current=setTimeout(resolve,ms);});
  let failed=false;
  const request=Promise.resolve().then(onSend).catch(()=>{failed=true;});
  await delay(reduce?0:480);
  if(token!==version.current)return;
  setStage('wait');await request;
  if(token!==version.current)return;
  if(failed){setStage('error');lock.current=false;return;}
  if(!reduce){setStage('fly');await delay(570);}
  if(token!==version.current)return;
  setStage('done');await delay(1000);
  if(token===version.current){setStage('ready');lock.current=false;}
 }
 const text=stage==='error'?'Try again':stage==='done'?'Sent':pending?'Sending':label;
 return <motion.button type="button" className="fold-send" data-state={stage} disabled={disabled||pending||stage==='done'} aria-label={text} aria-busy={pending} onClick={()=>void send()} whileTap={reduce?undefined:{scale:.96}}>
 <motion.span className="fold-send__plane" aria-hidden="true" animate={stage==='fly'&&!reduce?{x:[0,20,80],y:[0,-8,-70],rotate:[0,-20,-43],opacity:[1,1,0]}:{x:0,y:0,rotate:0,opacity:1}} transition={{duration:stage==='fly'?.57:.16}}>
 <motion.svg viewBox="0 0 32 32" fill="none" stroke="currentColor" strokeWidth="2.1" strokeLinecap="round" strokeLinejoin="round" className="fold-send__paper">
 {stage==='done'?<path d="M5.5 16 L12.5 23 L26.5 9"/>:stage==='error'?<path d="M5 11 A12 12 0 1 1 5 21 M5 4 V12 H13"/>:folds.map(([start,mid,end],i)=><motion.path key={i} initial={false} animate={{d:stage==='fold'&&!reduce?[start,mid,end]:pending?end:start,opacity:i===2&&!pending?0:1}} transition={{duration:stage==='fold'&&!reduce?.48:0}}/>)}
 </motion.svg></motion.span><span>{text}</span><span className="sr-only" role="status">{pending?'Sending':stage==='done'?'Sent':stage==='error'?'Send failed':''}</span>
 </motion.button>;
}
