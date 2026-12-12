import { createBrowserRouter, Navigate } from 'react-router-dom';
import { RequireAuth, RedirectIfAuthenticated } from '../auth/RequireAuth';
import { AppLayout } from '../components/layout/AppLayout';
import { OnboardingLayout } from '../features/onboarding/OnboardingLayout';
import { LandingPage } from '../features/landing/LandingPage';
import { LoginPage } from '../features/auth/LoginPage';
import { SignupPage } from '../features/auth/SignupPage';
import { ForgotPasswordPage } from '../features/auth/ForgotPasswordPage';
import { ResetPasswordPage } from '../features/auth/ResetPasswordPage';
import { StudentDashboard } from '../features/workspace/StudentDashboard';
import { StudentProfilePage } from '../features/workspace/StudentProfilePage';
import { ResumeWorkspacePage } from '../features/workspace/ResumeWorkspacePage';
import { ApplicationTrackerPage, NewApplicationPage, ApplicationDetailPage } from '../features/workspace/ApplicationTracker';

export const router = createBrowserRouter([
  { path: '/', element: <LandingPage /> },
  {
    path: '/login',
    element: (
      <RedirectIfAuthenticated>
        <LoginPage />
      </RedirectIfAuthenticated>
    ),
  },
  {
    path: '/signup',
    element: (
      <RedirectIfAuthenticated>
        <SignupPage />
      </RedirectIfAuthenticated>
    ),
  },
  { path: '/forgot-password', element: <ForgotPasswordPage /> },
  { path: '/reset-password', element: <ResetPasswordPage /> },
  {
    element: <RequireAuth />,
    children: [
      {
        path: '/onboarding',
        element: <OnboardingLayout />,
        children: [
          { index: true, element: <Navigate to="/onboarding/profile" replace /> },
          { path: 'profile', element: <StudentProfilePage onboarding /> },
          { path: 'resume', element: <ResumeWorkspacePage onboarding /> },
          { path: '*', element: <Navigate to="/app/dashboard" replace /> },
        ],
      },
      {
        path: '/app',
        element: <AppLayout />,
        children: [
          { index: true, element: <Navigate to="/app/dashboard" replace /> },
          { path: 'dashboard', element: <StudentDashboard /> },
          { path: 'profile', element: <StudentProfilePage /> },
          { path: 'resume', element: <ResumeWorkspacePage /> },
          { path: 'applications', element: <ApplicationTrackerPage /> },
          { path: 'applications/new', element: <NewApplicationPage /> },
          { path: 'applications/:applicationId', element: <ApplicationDetailPage /> },
          { path: '*', element: <Navigate to="/app/dashboard" replace /> },
        ],
      },
    ],
  },
  { path: '*', element: <Navigate to="/" replace /> },
]);
