import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { GraduationCap, Lock, Mail, ArrowRight, CheckCircle2 } from 'lucide-react';
import { Button } from '../../components/common/UIComponents';
import { useAuth } from '../../auth/AuthContext';

export const SignupPage: React.FC = () => {
  const navigate = useNavigate();
  const { signUp } = useAuth();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [error, setError] = useState('');
  const [confirmationMessage, setConfirmationMessage] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setConfirmationMessage('');

    if (password.length < 6) {
      setError('Password must be at least 6 characters.');
      return;
    }
    if (password !== confirmPassword) {
      setError('Passwords do not match.');
      return;
    }

    setLoading(true);
    try {
      const cleanEmail = email.trim();
      const { error: signUpError, needsEmailConfirmation } = await signUp(cleanEmail, password);
      if (signUpError) {
        setError(signUpError);
        return;
      }
      if (needsEmailConfirmation) {
        setConfirmationMessage('Check your email to confirm your account before signing in.');
        return;
      }
      navigate('/onboarding/profile', { replace: true });
    } catch {
      setError('Could not create your account. Try again.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#F5F6F4] flex flex-col justify-center items-center p-4">
      <div className="mb-8 text-center">
        <Link to="/" className="inline-flex items-center gap-2 mb-2">
          <div className="w-9 h-9 rounded bg-[#263747] text-white flex items-center justify-center font-bold shadow-xs">
            <GraduationCap className="w-5 h-5" />
          </div>
          <span className="font-bold text-xl tracking-tight text-[#263747]">NEXORA</span>
        </Link>
        <p className="text-xs text-charcoal-600">Start your organized placement journey</p>
      </div>

      <div className="w-full max-w-md bg-white border border-charcoal-200 rounded-lg shadow-card p-6 md:p-8">
        <h2 className="text-lg font-bold text-charcoal-900 mb-1">Create student account</h2>
        <p className="text-xs text-charcoal-600 mb-6">
          {import.meta.env.VITE_LOCAL_WORKSPACE === 'true'
            ? 'This account stays on this computer. Keep your password safe as email recovery is unavailable.'
            : 'Set up your placement profile, review your resume, and track applications.'}
        </p>

        {error && (
          <div role="alert" className="mb-4 p-3 bg-red-50 border border-red-200 rounded text-xs text-red-700">
            {error}
          </div>
        )}

        {confirmationMessage && (
          <div className="mb-4 p-3 bg-emerald-50 border border-emerald-200 rounded text-xs text-emerald-800 flex items-start gap-2" role="status">
            <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0 mt-0.5" />
            <span>{confirmationMessage}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-3.5">
          <div>
            <label htmlFor="signup-email" className="block text-xs font-semibold text-charcoal-700 mb-1">
              Email
            </label>
            <div className="relative">
              <Mail className="w-4 h-4 text-charcoal-600 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                id="signup-email"
                type="email"
                autoComplete="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
                placeholder="student@university.edu or personal email"
                className="w-full bg-white border border-charcoal-200 rounded-md py-2 pl-9 pr-3 text-xs text-charcoal-900 focus:outline-none focus:border-steel-500 focus:ring-1 focus:ring-steel-500"
              />
            </div>
            <p className="text-[11px] text-charcoal-500 mt-1">
              Open to students from any college, university, or institute.
            </p>
          </div>

          <div>
            <label htmlFor="signup-password" className="block text-xs font-semibold text-charcoal-700 mb-1">
              Create Password
            </label>
            <div className="relative">
              <Lock className="w-4 h-4 text-charcoal-600 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                id="signup-password"
                type="password"
                autoComplete="new-password"
                minLength={6}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                placeholder="At least 6 characters"
                className="w-full bg-white border border-charcoal-200 rounded-md py-2 pl-9 pr-3 text-xs text-charcoal-900 focus:outline-none focus:border-steel-500 focus:ring-1 focus:ring-steel-500"
              />
            </div>
          </div>

          <div>
            <label htmlFor="signup-confirm" className="block text-xs font-semibold text-charcoal-700 mb-1">
              Confirm Password
            </label>
            <div className="relative">
              <Lock className="w-4 h-4 text-charcoal-600 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                id="signup-confirm"
                type="password"
                autoComplete="new-password"
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                required
                placeholder="Re-enter password"
                className="w-full bg-white border border-charcoal-200 rounded-md py-2 pl-9 pr-3 text-xs text-charcoal-900 focus:outline-none focus:border-steel-500 focus:ring-1 focus:ring-steel-500"
              />
            </div>
          </div>

          <Button
            type="submit"
            variant="primary"
            className="w-full mt-3"
            disabled={loading}
            icon={loading ? undefined : <ArrowRight className="w-4 h-4" />}
          >
            {loading ? 'Creating account...' : 'Continue to Onboarding'}
          </Button>
        </form>

        <div className="mt-6 pt-5 border-t border-charcoal-100 text-center text-xs text-charcoal-600">
          <span>Already have an account? </span>
          <Link to="/login" className="text-steel-600 font-semibold hover:underline">
            Sign in
          </Link>
        </div>
      </div>
    </div>
  );
};
