import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Menu } from 'lucide-react';
import { useAuth } from '../../auth/AuthContext';
import { Button } from '../common/UIComponents';

export function TopHeader({ onOpenMobile }: { onOpenMobile: () => void }) {
  const { user, signOut } = useAuth();
  const navigate = useNavigate();
  const [signingOut, setSigningOut] = useState(false);
  const [error, setError] = useState('');

  async function logout() {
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
        <h1 className="text-sm font-extrabold text-charcoal-900">Student workspace</h1>
      </div>
      <div className="flex min-w-0 items-center gap-3">
        <span className="hidden truncate text-sm text-charcoal-600 sm:block">{user?.email}</span>
        <Button type="button" variant="outline" size="sm" disabled={signingOut} onClick={logout}>Sign out</Button>
      </div>
      {error && <p role="alert" className="w-full text-sm text-red-800">{error}</p>}
    </header>
  );
}
