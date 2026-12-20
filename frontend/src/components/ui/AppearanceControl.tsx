import {useState,useLayoutEffect} from 'react';
import {useAuth} from '../../auth/AuthContext';
export function AppearanceControl({label='Appearance'}:{label?:string}){
 const {user}=useAuth();const key='nexora-appearance-'+(user?.id??'guest');
 const read=()=>{try{const value=localStorage.getItem(key);return value==='light'||value==='dark'?value:'system'}catch{return 'system'}};
 const [appearance,setAppearance]=useState(read);
 useLayoutEffect(()=>{
  const media=matchMedia('(prefers-color-scheme: dark)');
  const apply=()=>{document.documentElement.dataset.theme=appearance==='system'?(media.matches?'dark':'light'):appearance;};
  const synchronize=()=>{try{const value=localStorage.getItem(key);setAppearance(value==='light'||value==='dark'?value:'system');}catch{/* Keep current choice. */}};
  apply();media.addEventListener('change',apply);window.addEventListener('nexora-appearance-change',synchronize);window.addEventListener('storage',synchronize);
  return ()=>{media.removeEventListener('change',apply);window.removeEventListener('nexora-appearance-change',synchronize);window.removeEventListener('storage',synchronize);};
 },[appearance,key]);
 function change(value:string){setAppearance(value);try{localStorage.setItem(key,value);window.dispatchEvent(new Event('nexora-appearance-change'));}catch{/* Continue without browser storage. */}}
 return <label className="appearance-control"><span>{label}</span><select aria-label={label} value={appearance} onChange={e=>change(e.target.value)}><option value="system">System</option><option value="light">Light</option><option value="dark">Dark</option></select></label>;
}
