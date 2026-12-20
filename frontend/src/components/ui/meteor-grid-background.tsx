import {useEffect,useRef} from 'react';
import * as THREE from 'three';
import {EffectComposer} from 'three/examples/jsm/postprocessing/EffectComposer.js';
import {RenderPass} from 'three/examples/jsm/postprocessing/RenderPass.js';
import {UnrealBloomPass} from 'three/examples/jsm/postprocessing/UnrealBloomPass.js';
import {OutputPass} from 'three/examples/jsm/postprocessing/OutputPass.js';
// Keep the measured quality tier across SPA visits, but retry full quality after a reload.
let constrainedHero = false;

// Adapted from the owner-supplied Meteor Grid: instanced graphite blocks, scan waves, meteor shield, click pulse and bloom.
export default function MeteorGrid({variant="hero"}:{variant?:"hero"|"auth"}){
 const root=useRef<HTMLDivElement>(null),canvas=useRef<HTMLCanvasElement>(null);
 useEffect(()=>{
  const host=root.current,element=canvas.current;if(!host||!element)return;
  let renderer:THREE.WebGLRenderer;
  try{renderer=new THREE.WebGLRenderer({canvas:element,antialias:false,powerPreference:'low-power'});}catch{return;}
  const preference=matchMedia('(prefers-reduced-motion: reduce)');
  let reduced=preference.matches||variant==='auth';
  let slowFrames=0;
  let constrained=variant==='hero' && constrainedHero;
  const budgetRatio = Math.min(.55, devicePixelRatio);
  let stalledFrames=0, still=false;
  renderer.setPixelRatio(constrained ? budgetRatio : Math.min(devicePixelRatio,1.5));renderer.toneMapping=THREE.ACESFilmicToneMapping;
  const scene=new THREE.Scene();scene.background=new THREE.Color('#080b13');scene.fog=new THREE.Fog('#080b13',24,62);
  scene.add(new THREE.HemisphereLight('#9ba9dc','#11121a',1.5));
  const light=new THREE.DirectionalLight('#a3b4ff',2);light.position.set(-8,14,-14);scene.add(light);
  const camera=new THREE.PerspectiveCamera(32,1,.5,90);
  const composer=new EffectComposer(renderer);composer.addPass(new RenderPass(scene,camera));const bloom=new UnrealBloomPass(new THREE.Vector2(1,1),variant==="auth"?.18:.28,.4,.72);bloom.enabled=!constrained;composer.addPass(bloom);const output=new OutputPass();composer.addPass(output);
  const columns=host.clientWidth<768?36:56,rows=32,dummy=new THREE.Object3D();
  const box=new THREE.BoxGeometry(.91,1,.91).translate(0,.5,0),material=new THREE.MeshStandardMaterial({color:'#242833',roughness:.62,metalness:.16});
  const field=new THREE.InstancedMesh(box,material,columns*rows);field.frustumCulled=false;scene.add(field);
  const ground=new THREE.Mesh(new THREE.PlaneGeometry(columns,rows),new THREE.MeshBasicMaterial({color:'#152050'}));ground.rotation.x=-Math.PI/2;ground.position.set(0,-.05,6-rows/2);scene.add(ground);
  const meteor=new THREE.Mesh(new THREE.SphereGeometry(.17,8,8),new THREE.MeshBasicMaterial({color:new THREE.Color('#8BA4FF').multiplyScalar(4),toneMapped:false}));scene.add(meteor);
  const impact=new THREE.Mesh(new THREE.RingGeometry(.9,1.05,6),new THREE.MeshBasicMaterial({color:'#8ba4ff',transparent:true,opacity:0,side:THREE.DoubleSide,depthWrite:false}));impact.rotation.x=-Math.PI/2;scene.add(impact);
  const trail=new THREE.InstancedMesh(new THREE.BoxGeometry(.15,.15,.15),new THREE.MeshBasicMaterial({color:new THREE.Color("#8ba4ff").multiplyScalar(2),toneMapped:false}),6);scene.add(trail);trail.frustumCulled=false;const shards=new THREE.InstancedMesh(new THREE.BoxGeometry(.08,.08,.08),new THREE.MeshBasicMaterial({color:new THREE.Color("#b4caff").multiplyScalar(2),toneMapped:false}),24);scene.add(shards);shards.frustumCulled=false;const pulseLight=new THREE.PointLight('#8ba4ff',0,16);scene.add(pulseLight);
  let frame=0,visible=false,disposed=false,clock=0,last=0,pulse=-100,px=0,py=0,lost=false;
  const base=new THREE.Color('#30394b'),scan=new THREE.Color('#718fff'),color=new THREE.Color();
  const render=(now:number)=>{
   frame=0;
   if(disposed||lost||!visible||document.hidden){last=0;return;}
   if (last && !reduced && !still) {
    const interval = now - last;
    if (!constrained) {
     slowFrames = interval > 40 ? slowFrames + 1 : 0;
     if (slowFrames >= 6 || (slowFrames >= 2 && interval > 160)) {
      constrained = constrainedHero = true;
      renderer.setPixelRatio(budgetRatio);
      composer.setPixelRatio(budgetRatio);
      bloom.enabled = false;
     }
    } else {
     // Avoid replacing saved GPU work with more draws on slow devices.
     if (interval < 1000 / 24 - 1) {
      frame = requestAnimationFrame(render);
      return;
     }
     stalledFrames = interval > 160 ? stalledFrames + 1 : 0;
     // Keep the last frame if even the low-resolution scene is unusable.
     if (stalledFrames >= 4) still = true;
    }
   }
   clock+=last?Math.min(.05,(now-last)/1000):.016;last=now;const t=reduced?3:clock;
   for(let i=0;i<columns*rows;i++){const x=i%columns-columns/2,z=6-Math.floor(i/columns),h=.2+.85*(.5+.5*Math.sin(x*.2+z*.22));const d=x-(t*4% (columns+12)-columns/2-6),d2=x-((t*4+(columns+12)/2)%(columns+12)-columns/2-6),wave=reduced?0:Math.max(Math.exp(-d*d/12),Math.exp(-d2*d2/12)),ring=Math.exp(-Math.pow((Math.hypot(x,z+9)-(t-pulse)*16)/1.1,2))*Math.max(0,1-(t-pulse)/1.6);
    dummy.position.set(x,0,z);dummy.scale.set(1,h*(1+wave*.32+ring),1);dummy.updateMatrix();field.setMatrixAt(i,dummy.matrix);color.copy(base).lerp(scan,Math.min(.9,wave*.85+ring));field.setColorAt(i,color);}
   field.instanceMatrix.needsUpdate=true;if(field.instanceColor)field.instanceColor.needsUpdate=true;
   const age=t%5,progress=Math.min(1,age/2);
   meteor.visible=!reduced&&age<2;meteor.position.set(7*(1-progress),8-5.2*progress,-13+4*progress);for(let i=0;i<6;i++){const p=progress-i*.055;dummy.position.set(7*(1-p),8-5.2*p,-13+4*p);dummy.scale.setScalar(!reduced&&age<2&&p>=0?1-i*.12:0.0001);dummy.updateMatrix();trail.setMatrixAt(i,dummy.matrix);}trail.instanceMatrix.needsUpdate=true;for(let i=0;i<24;i++){const a=i*Math.PI*2/24,elapsed=age-2;dummy.position.set(Math.cos(a)*elapsed*3,2.8+Math.sin(i)*elapsed,-9+Math.sin(a)*elapsed*3);dummy.rotation.set(i+elapsed,elapsed*3,0);dummy.scale.setScalar(!reduced&&elapsed>=0&&elapsed<.85?Math.max(.001,1-elapsed/.85):.0001);dummy.updateMatrix();shards.setMatrixAt(i,dummy.matrix);}shards.instanceMatrix.needsUpdate=true;dummy.rotation.set(0,0,0);
   impact.position.set(0,2.8,-9);impact.scale.setScalar(1+Math.max(0,age-2)*2);impact.material.opacity=!reduced&&age>=2?Math.max(0,1-(age-2)/1.2):0;
   pulseLight.intensity=impact.material.opacity*12;pulseLight.position.set(0,2.8,-9);
   camera.position.set(px*.45,host.clientWidth<768?13:10.5-py*.3,15.5);camera.lookAt(0,.3,-9);composer.render();
   if(!still&&!reduced&&visible&&!document.hidden)frame=requestAnimationFrame(render);else last=0;
  };
  const wake=()=>{if(!frame&&visible&&!document.hidden&&!lost&&!disposed)frame=requestAnimationFrame(render);};
  const resize=()=>{const w=Math.max(1,host.clientWidth),h=Math.max(1,host.clientHeight);renderer.setSize(w,h,false);composer.setSize(w,h);camera.aspect=w/h;camera.fov=w/h<1?48:32;camera.updateProjectionMatrix();wake();};
  const syncVisibility=()=>{
   if (visible && !document.hidden) { wake(); return; }
   cancelAnimationFrame(frame);
   frame=0;
   last=slowFrames=stalledFrames=0;
  };
  const observe=new IntersectionObserver(([entry])=>{visible=entry.isIntersecting;syncVisibility();});observe.observe(host);
  const motionChanged=()=>{reduced=preference.matches||variant==='auth';px=py=0;pulse=-100;last=0;still=false;stalledFrames=0;wake();};
  preference.addEventListener('change',motionChanged);
  const sizes=new ResizeObserver(resize);sizes.observe(host);resize();
  const parent=host.parentElement??host;
  const move=(e:PointerEvent)=>{const rect=host.getBoundingClientRect();px=(e.clientX-rect.left)/rect.width*2-1;py=(e.clientY-rect.top)/rect.height*2-1;};
  const click=(e:PointerEvent)=>{if(!reduced&&!(e.target instanceof Element&&e.target.closest('a,button,input,select,textarea')))pulse=clock;};
  const contextLost=(e:Event)=>{e.preventDefault();lost=true;cancelAnimationFrame(frame);frame=0;element.style.visibility='hidden';};
  const contextRestored=()=>{lost=false;element.style.visibility='visible';wake();};
  parent.addEventListener('pointermove',move);parent.addEventListener('pointerup',click);document.addEventListener('visibilitychange',syncVisibility);element.addEventListener('webglcontextlost',contextLost);element.addEventListener('webglcontextrestored',contextRestored);
  return ()=>{disposed=true;preference.removeEventListener('change',motionChanged);cancelAnimationFrame(frame);observe.disconnect();sizes.disconnect();parent.removeEventListener('pointermove',move);parent.removeEventListener('pointerup',click);document.removeEventListener('visibilitychange',syncVisibility);element.removeEventListener('webglcontextlost',contextLost);element.removeEventListener('webglcontextrestored',contextRestored);scene.traverse(o=>{if(o instanceof THREE.InstancedMesh)o.dispose();if(o instanceof THREE.Mesh){o.geometry.dispose();if(!Array.isArray(o.material))o.material.dispose();}});bloom.dispose();output.dispose();composer.dispose();renderer.dispose();
   // React may remount effects on the same canvas in development.
   queueMicrotask(()=>{if(!element.isConnected)renderer.forceContextLoss();});};
 },[variant]);
 return <div className="meteor-grid" ref={root} aria-hidden="true" data-slot="meteor-grid"><canvas ref={canvas}/></div>;
}

