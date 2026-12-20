import { useEffect, useRef, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { CommandPalette } from '../ui/CommandPalette';
import { AppearanceControl } from '../ui/AppearanceControl';
import { Bell, Menu } from 'lucide-react';
import { useAuth } from '../../auth/AuthContext';
import { Button } from '../common/UIComponents';

export function TopHeader({ onOpenMobile }: { onOpenMobile: () => void }) {
  const { user, signOut } = useAuth();
  const navigate = useNavigate();
  const [signingOut, setSigningOut] = useState(false);
  const [error, setError] = useState('');
  const [menuRoute, setMenuRoute] = useState<string | null>(null);
  const menu = useRef<HTMLDivElement>(null);
  const trigger = useRef<HTMLButtonElement>(null);
  const location = useLocation();
  const menuOpen = menuRoute === location.key;
  useEffect(() => {
    if (!menuOpen) return;
    const closeOutside = (event: PointerEvent) => {
      if (!menu.current?.contains(event.target as Node)) setMenuRoute(null);
    };
    const escape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') { setMenuRoute(null); trigger.current?.focus(); }
    };
    document.addEventListener('pointerdown', closeOutside);
    document.addEventListener('keydown', escape);
    return () => { document.removeEventListener('pointerdown', closeOutside); document.removeEventListener('keydown', escape); };
  }, [menuOpen]);

  async function logout() {
    setMenuRoute(null);
    setError('');
    setSigningOut(true);
    try {
      const result = await signOut();
      if (result.error) setError(result.error);
      else navigate('/login', { replace: true });
    } catch {
      setError('Could not sign out. Try again.');
    } finally {
      setSigningOut(false);
    }
  }

  return (
    <header className="sticky top-0 z-30 flex min-h-16 flex-wrap items-center justify-between gap-2 border-b border-black/[0.06] bg-[#F4F2EC] px-4 py-2 md:px-8">
      <div className="flex items-center gap-2">
        <button type="button" onClick={onOpenMobile} aria-label="Open mobile navigation" className="rounded-md p-2 hover:bg-black/5 lg:hidden">
          <Menu className="h-5 w-5" />
        </button>
        <CommandPalette/>
      </div>
      <div className="flex min-w-0 items-center gap-3">
        <Link to="/app/dashboard#notifications" aria-label="Notifications" title="Notifications" className="p-2"><Bell size={17}/></Link><div className="precision-account" ref={menu} onBlur={e=>{if(!e.currentTarget.contains(e.relatedTarget))setMenuRoute(null);}}><button ref={trigger} type="button" aria-label="Account menu" aria-expanded={menuOpen} aria-controls="account-menu" onClick={()=>setMenuRoute(menuOpen ? null : location.key)}><span className="account-avatar">{user?.email?.[0]?.toUpperCase()??"N"}</span></button><div className="account-menu" id="account-menu" hidden={!menuOpen} onChange={()=>{setMenuRoute(null);trigger.current?.focus();}}><p className="break-all">{user?.email}</p><AppearanceControl/>
        <Button type="button" variant="outline" size="sm" disabled={signingOut} onClick={logout}>Sign out</Button></div></div>
      </div>
      {error && <p role="alert" className="w-full text-sm text-red-800">{error}</p>}
    </header>
  );
}



