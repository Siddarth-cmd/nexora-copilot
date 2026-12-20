import React, { lazy, Suspense, useState } from 'react';
import { Link } from 'react-router-dom';
import { Eye, EyeOff, Lock, Mail, ArrowRight, ArrowLeft } from 'lucide-react';
import { Brand } from '../../components/ui/Brand';
import { TextDecode } from '../../components/ui/text-decode';
import { Button } from '../../components/common/UIComponents';
import { useAuth } from '../../auth/AuthContext';

const MeteorGrid = lazy(()=>import('../../components/ui/meteor-grid-background'));

export const LoginPage: React.FC = () => {
  const { signIn } = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');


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
    } catch {
      setError('Could not sign in. Try again.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="nx-auth min-h-screen flex">
      {/* Left Column: Form Section */}
      <div className="w-full lg:w-1/2 flex flex-col justify-between p-6 sm:p-10 md:p-12 lg:p-16">
        {/* Top Navigation */}
        <div className="flex items-center justify-between">
          <Brand/>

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
                  aria-label={showPassword?"Hide password":"Show password"} onClick={() => setShowPassword(!showPassword)}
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

      <div className="auth-art hidden lg:flex"><Suspense fallback={<div className="meteor-fallback"/>}><MeteorGrid variant="auth"/></Suspense><div className="auth-art-shade" aria-hidden="true"/><h2>Make your next move<br/><TextDecode text="deliberate."/></h2></div></div>
  );
};

