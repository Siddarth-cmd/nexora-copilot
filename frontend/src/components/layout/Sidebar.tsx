import { NavLink } from 'react-router-dom';
import { ChevronLeft, ChevronRight, X } from 'lucide-react';
import { Brand } from '../ui/Brand';
import { cn } from '../../lib/utils';

import {navigation} from './navigation';
interface SidebarProps {
  collapsed: boolean;
  onToggleCollapse: () => void;
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

export function Sidebar({ collapsed, onToggleCollapse, mobileOpen, onCloseMobile }: SidebarProps) {
  return (
    <>
      {mobileOpen && (
        <button type="button" tabIndex={-1} aria-label="Close navigation" onClick={onCloseMobile} className="fixed inset-0 z-40 bg-navy-950/60 lg:hidden" />
      )}
      <aside className={cn(
        'fixed inset-y-0 left-0 z-50 flex flex-col border-r border-white/10 bg-navy-900 text-slate-200 nx-sidebar transition-all',
        collapsed ? 'w-[232px] lg:w-[64px]' : 'w-[232px]',
        mobileOpen ? 'visible translate-x-0' : 'invisible -translate-x-full lg:visible lg:translate-x-0',
      )}>
        <div className="flex h-14 shrink-0 items-center justify-between gap-2 border-b border-white/10 px-3">
          <Brand compact={collapsed}/>
          <button type="button" onClick={onCloseMobile} aria-label="Close navigation" className="rounded p-1 hover:bg-white/10 lg:hidden">
            <X className="h-4 w-4" />
          </button>
          <button type="button" onClick={onToggleCollapse} aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'} className="hidden rounded p-1 hover:bg-white/10 lg:block">
            {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          </button>
        </div>
        <nav className="space-y-1 p-3 min-h-0 overflow-y-auto" aria-label="Workspace">
          {navigation.map(({ name, path, icon: Icon,group },index) => ( <div key={path}>{(index===0||navigation[index-1].group!==group)&&<p className={cn("sidebar-group",collapsed&&"lg:hidden")}>{group}</p>}
            <NavLink to={path} onClick={onCloseMobile} aria-label={name} title={collapsed ? name : undefined}
              className={({ isActive }) => cn(
                'flex items-center gap-3 rounded-md px-3 py-2 text-sm font-semibold',
                isActive ? 'bg-white/15 text-white' : 'text-slate-300 hover:bg-white/5 hover:text-white',
              )}>
              <Icon className="h-4 w-4 shrink-0" />
              <span className={cn(collapsed && 'lg:hidden')}>{name}</span>
            </NavLink></div>
          ))}
        </nav>
      </aside>
    </>
  );
}






