import {useReducedMotion} from '../../lib/useReducedMotion';
import {decodeFrame} from '../../lib/designUtils';
import {useEffect,useRef} from 'react';
export function TextDecode({text,duration=650}:{text:string;duration?:number}) {
 const reduced=useReducedMotion();
 const element=useRef<HTMLSpanElement>(null);
 useEffect(()=>{
  const node=element.current;
  if(!node||reduced)return;
  let frame=0;const start=performance.now(),glyphs='ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789';
  function tick(now:number){
   const progress=Math.min(1,(now-start)/duration);
   if(node)node.textContent=decodeFrame(text,progress,()=>glyphs[Math.floor(Math.random()*glyphs.length)]);
   if(progress<1)frame=requestAnimationFrame(tick);
  }
  frame=requestAnimationFrame(tick);
  return ()=>{cancelAnimationFrame(frame);node.textContent=text;};
 },[text,duration,reduced]);
 return <span className="decode"><span className="sr-only">{text}</span><span aria-hidden="true" className="decode-reserve">{text}</span><span ref={element} aria-hidden="true" className="decode-glyphs">{text}</span></span>;
}


