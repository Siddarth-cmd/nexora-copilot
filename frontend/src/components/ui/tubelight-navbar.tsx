import {useLayoutEffect,useRef} from 'react';
import {isActiveDestination} from '../../lib/designUtils';
import { Link, useLocation } from 'react-router-dom';
import type { LucideIcon } from 'lucide-react';
export type NavItem = { name: string; path: string; icon: LucideIcon };
export function TubelightNavbar({items,className=''}:{items:NavItem[];className?:string}) {
 const {pathname}=useLocation();const nav=useRef<HTMLElement>(null);const indicator=useRef<HTMLSpanElement>(null);
 useLayoutEffect(()=>{
  const surface=nav.current,light=indicator.current;if(!surface||!light)return;
  const update=()=>{const active=surface.querySelector<HTMLAnchorElement>('[aria-current="page"]');if(!active){light.style.opacity='0';return;}light.style.opacity='1';light.style.width=active.offsetWidth+'px';light.style.height=active.offsetHeight+'px';light.style.transform='translate('+active.offsetLeft+'px,'+active.offsetTop+'px)';};
  update();const resize=new ResizeObserver(update);resize.observe(surface);return ()=>resize.disconnect();
 },[pathname,items.length]);
 return <nav ref={nav} aria-label="Quick navigation" className={'tube-nav '+className}><span className="tube-indicator" ref={indicator} aria-hidden="true"/>{items.map(({name,path,icon:Icon})=>{
  const active=isActiveDestination(pathname,path);
  return <Link key={path} to={path} aria-label={name} aria-current={active?'page':undefined} className={active?'active':''}><Icon size={18}/><span>{name}</span></Link>;
 })}</nav>;
}
