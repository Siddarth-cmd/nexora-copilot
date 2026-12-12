import { NavLink } from 'react-router-dom';
import { ChevronLeft, ChevronRight, FileText, FolderGit2, GraduationCap, LayoutDashboard, User, X } from 'lucide-react';
import { cn } from '../../lib/utils';

const navigation = [
  { name: 'Dashboard', path: '/app/dashboard', icon: LayoutDashboard },
  { name: 'Academic profile', path: '/app/profile', icon: User },
  { name: 'Resume', path: '/app/resume', icon: FileText },
  { name: 'Applications', path: '/app/applications', icon: FolderGit2 },
];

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
        'fixed inset-y-0 left-0 z-50 flex flex-col border-r border-white/10 bg-navy-900 text-slate-200 shadow-hero transition-all',
        collapsed ? 'w-64 lg:w-18' : 'w-64',
        mobileOpen ? 'visible translate-x-0' : 'invisible -translate-x-full lg:visible lg:translate-x-0',
      )}>
        <div className="flex h-16 shrink-0 items-center justify-between gap-2 border-b border-white/10 px-3">
          <NavLink to="/app/dashboard" aria-label="Nexora dashboard" onClick={onCloseMobile} className="flex min-w-0 items-center gap-2">
            <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-coral-500 text-white">
              <GraduationCap className="h-5 w-5" />
            </span>
            <span className={cn('font-extrabold text-white', collapsed && 'lg:hidden')}>NEXORA</span>
          </NavLink>
          <button type="button" onClick={onCloseMobile} aria-label="Close navigation" className="rounded p-1 hover:bg-white/10 lg:hidden">
            <X className="h-4 w-4" />
          </button>
          <button type="button" onClick={onToggleCollapse} aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'} className="hidden rounded p-1 hover:bg-white/10 lg:block">
            {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          </button>
        </div>
        <nav className="space-y-1 p-3" aria-label="Workspace">
          {navigation.map(({ name, path, icon: Icon }) => (
            <NavLink key={path} to={path} onClick={onCloseMobile} aria-label={name} title={collapsed ? name : undefined}
              className={({ isActive }) => cn(
                'flex items-center gap-3 rounded-xl px-3 py-3 text-sm font-semibold',
                isActive ? 'bg-white/15 text-white' : 'text-slate-300 hover:bg-white/5 hover:text-white',
              )}>
              <Icon className="h-4 w-4 shrink-0" />
              <span className={cn(collapsed && 'lg:hidden')}>{name}</span>
            </NavLink>
          ))}
        </nav>
      </aside>
    </>
  );
}
