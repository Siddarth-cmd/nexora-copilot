import {useLayoutEffect,useEffect,useRef} from 'react';
export function VanishingInput({value,onChange,success}:{value:string;onChange:(value:string)=>void;success:number}){
 const input=useRef<HTMLTextAreaElement>(null),canvas=useRef<HTMLCanvasElement>(null),previous=useRef('');
 useLayoutEffect(()=>{
  const field=input.current;
  if(field){field.style.height='auto';field.style.height=Math.min(field.scrollHeight+2,144)+'px'}
 },[value]);
 useEffect(()=>{
  if(!success||!previous.current)return;
  const text=previous.current;previous.current='';
  const node=canvas.current,field=input.current;
  if(!node||!field||matchMedia('(prefers-reduced-motion: reduce)').matches)return;
  const rect=field.getBoundingClientRect(),scale=Math.min(devicePixelRatio,2);
  node.width=rect.width*scale;node.height=rect.height*scale;
  const ctx=node.getContext('2d');if(!ctx)return;
  ctx.scale(scale,scale);ctx.font=getComputedStyle(field).font;ctx.fillStyle=getComputedStyle(field).color;
  ctx.fillText(text.slice(0,160),10,20,rect.width-20);
  const pixels=ctx.getImageData(0,0,node.width,node.height).data;
  const particles:{x:number;y:number;vx:number;vy:number}[]=[];
  for(let y=0;y<node.height;y+=3)for(let x=0;x<node.width;x+=3)if(pixels[(y*node.width+x)*4+3]>100)particles.push({x:x/scale,y:y/scale,vx:(Math.random()-.5)*60,vy:-Math.random()*55});
  const start=performance.now();let frame=0;
  function animate(now:number){
   if(!ctx)return;
   if(document.hidden||matchMedia('(prefers-reduced-motion: reduce)').matches){
    ctx.clearRect(0,0,rect.width,rect.height);
    return;
   }
   const t=(now-start)/450;ctx.clearRect(0,0,rect.width,rect.height);if(t>=1)return;ctx.globalAlpha=1-t;for(const p of particles)ctx.fillRect(p.x+p.vx*t,p.y+p.vy*t+t*t*18,1.6,1.6);frame=requestAnimationFrame(animate);}
  frame=requestAnimationFrame(animate);
  return ()=>{cancelAnimationFrame(frame);ctx.clearRect(0,0,rect.width,rect.height);};
 },[success]);
 return <div className="vanishing-field"><textarea ref={input} aria-label="Message" className="w-full border rounded-md p-2 text-sm" placeholder="Ask about a role, your evidence or next steps…" rows={2} maxLength={4000} required value={value} onChange={e=>{previous.current=e.target.value;onChange(e.target.value);}}/><canvas aria-hidden="true" ref={canvas}/></div>;
}
