import React, { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { GraduationCap, Eye, EyeOff, Lock, Mail, ArrowRight, ArrowLeft } from 'lucide-react';
import { Button } from '../../components/common/UIComponents';
import { useAuth } from '../../auth/AuthContext';

export const LoginPage: React.FC = () => {
  const navigate = useNavigate();
  const location = useLocation();
  const { signIn } = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const from = (location.state as { from?: { pathname?: string } } | null)?.from?.pathname || '/app/dashboard';

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');

    if (!email || !password) {
      setError('Enter your email and password.');
      return;
    }

    setLoading(true);
    try {
      const { error: signInError } = await signIn(email.trim(), password);
      if (signInError) {
        setError(signInError);
        return;
      }
      navigate(from, { replace: true });
    } catch {
      setError('Could not sign in. Try again.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#F8F9FA] flex">
      {/* Left Column: Form Section */}
      <div className="w-full lg:w-1/2 flex flex-col justify-between p-6 sm:p-10 md:p-12 lg:p-16">
        {/* Top Navigation */}
        <div className="flex items-center justify-between">
          <Link to="/" className="inline-flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-sm bg-[#162232] text-white flex items-center justify-center font-bold shadow-xs">
              <GraduationCap className="w-4 h-4 text-coral-400" />
            </div>
            <div className="flex items-baseline gap-2">
              <span className="font-display font-black text-xl tracking-tight text-slate-900">NEXORA</span>
              <span className="text-[10px] text-slate-500 font-mono tracking-wider uppercase">
                Co-pilot
              </span>
            </div>
          </Link>

          <Link 
            to="/" 
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-500 hover:text-slate-900 transition-colors"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            <span>Back to website</span>
          </Link>
        </div>

        {/* Center Content Box */}
        <div className="max-w-md w-full mx-auto my-auto py-8">
          <div className="mb-6">
            <h1 className="font-display text-2xl sm:text-3xl font-extrabold text-slate-900 tracking-tight">
              Welcome back
            </h1>
            <p className="text-xs sm:text-sm text-slate-600 mt-1.5">
              Sign in to your placement workspace.
            </p>
          </div>

          {error && (
            <div role="alert" className="mb-4 p-3 bg-red-50 border border-red-200 rounded text-xs text-red-700">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label htmlFor="login-email" className="block text-xs font-semibold text-slate-700 mb-1.5">
                Email
              </label>
              <div className="relative">
                <Mail className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  id="login-email"
                  type="email"
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                  placeholder="your.email@university.edu"
                  className="w-full bg-white border border-slate-200 rounded-lg py-2.5 pl-9 pr-3 text-xs text-slate-900 focus:outline-none focus:border-coral-500 focus:ring-2 focus:ring-coral-500/10 transition-all"
                />
              </div>
            </div>

            <div>
              <div className="flex items-center justify-between mb-1.5">
                <label htmlFor="login-password" className="block text-xs font-semibold text-slate-700">
                  Password
                </label>
                {import.meta.env.VITE_LOCAL_WORKSPACE === 'true' ? <span className="text-xs">Local account</span> : <Link to="/forgot-password" className="text-xs text-coral-600 hover:underline font-medium">
                  Forgot password?
                </Link>}
              </div>
              <div className="relative">
                <Lock className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  id="login-password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                  placeholder="••••••••••••"
                  className="w-full bg-white border border-slate-200 rounded-lg py-2.5 pl-9 pr-10 text-xs text-slate-900 focus:outline-none focus:border-coral-500 focus:ring-2 focus:ring-coral-500/10 transition-all"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600"
                >
                  {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                </button>
              </div>
            </div>

            <Button
              type="submit"
              variant="primary"
              className="w-full mt-2 py-3 bg-coral-500 hover:bg-coral-600 text-white font-bold text-xs uppercase tracking-wider rounded-lg shadow-card hover:shadow-float transition-all"
              disabled={loading}
              icon={loading ? undefined : <ArrowRight className="w-4 h-4" />}
            >
              {loading ? 'Signing in...' : 'Sign in to Nexora'}
            </Button>
          </form>

          <div className="mt-6 pt-5 border-t border-slate-200 text-center text-xs text-slate-600">
            <span>Don't have an account yet? </span>
            <Link to="/signup" className="text-coral-600 font-semibold hover:underline">
              Create an account
            </Link>
          </div>
        </div>

        {/* Footer info */}
        <div className="text-xs text-slate-400 flex items-center justify-between pt-4">
          <span>Nexora © 2026</span>
          <span className="font-mono text-[11px] text-slate-400">Open to Students Worldwide</span>
        </div>
      </div>

      {/* Right Column: Seamless Blended Illustration (No separate rectangle box) */}
      <div className="hidden lg:flex lg:w-1/2 bg-white items-center justify-center p-8 sm:p-12 md:p-16 border-l border-slate-200/60 relative overflow-hidden">
        {/* Soft Ambient Radial Tint matching illustration tones */}
        <div className="absolute w-[480px] h-[480px] rounded-full bg-sky-50/60 blur-3xl pointer-events-none" />

        {/* User's Exact High-Res Illustration Seamlessly Blended */}
        <img
          src="/images/interview-illustration.png"
          alt="Placement Interview"
          className="w-full h-auto max-h-[82vh] max-w-xl object-contain mix-blend-multiply select-none relative z-10"
        />
      </div>
    </div>
  );
};
