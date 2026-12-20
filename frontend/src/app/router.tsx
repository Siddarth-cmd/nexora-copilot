import {Suspense} from 'react';
import {LandingPage,ResumeStudioPage,AssistantPage} from './lazyPages';
import { createBrowserRouter, Navigate } from 'react-router-dom';
import { RequireAuth, RedirectIfAuthenticated } from '../auth/RequireAuth';
import { AppLayout } from '../components/layout/AppLayout';
import { OnboardingLayout } from '../features/onboarding/OnboardingLayout';
import { LoginPage } from '../features/auth/LoginPage';
import { SignupPage } from '../features/auth/SignupPage';
import { ForgotPasswordPage } from '../features/auth/ForgotPasswordPage';
import { ResetPasswordPage } from '../features/auth/ResetPasswordPage';
import { AISettings } from '../features/workspace/AISettings';
import { Opportunities } from '../features/workspace/Opportunities';
import { ApprovalCentrePage, CalendarPage } from '../features/workspace/CareerOperations';
import { SkillRoadmapPage } from '../features/roadmap/SkillRoadmapPage';
import { InterviewPrepPage } from './lazyPages';
import { InterviewSessionPage } from '../features/interview/InterviewSessionPage';
import { StudentDashboard } from '../features/workspace/StudentDashboard';
import { StudentProfilePage } from '../features/workspace/StudentProfilePage';
import { ResumeWorkspacePage } from '../features/workspace/ResumeWorkspacePage';
import { ApplicationTrackerPage, NewApplicationPage, ApplicationDetailPage } from '../features/workspace/ApplicationTracker';

export const router = createBrowserRouter([
  { path: '/jobs', element: <Opportunities guest /> },
  { path: '/', element: <Suspense fallback={<p role='status'>Loading workspace…</p>}><LandingPage /></Suspense> },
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
          { index: true, element: <StudentProfilePage onboarding /> },
          { path: 'profile', element: <StudentProfilePage onboarding /> },
          ...['preferences','resume','review','summary'].map(path => ({ path, element: <StudentProfilePage key={path} onboarding /> })),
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
          { path: 'ai', element: <AISettings /> },
          { path: 'studio', element: <Suspense fallback={<p role='status'>Loading workspace…</p>}><ResumeStudioPage /></Suspense> },
          { path: 'jobs', element: <Opportunities /> },
          { path: 'jobs/:id', element: <Opportunities /> },
          { path: 'resume', element: <ResumeWorkspacePage /> },
          { path: 'applications', element: <ApplicationTrackerPage /> },
          { path: 'approvals', element: <ApprovalCentrePage /> },
          { path: 'calendar', element: <CalendarPage /> },
          { path: 'copilot', element: <Suspense fallback={<p role='status'>Loading workspace…</p>}><AssistantPage /></Suspense> },
          { path: 'assistant', element: <Navigate to='/app/copilot' replace /> },
          { path: 'roadmap', element: <SkillRoadmapPage /> },
          { path: 'interview-prep', element: <Suspense fallback={<p role="status">Loading practice modes…</p>}><InterviewPrepPage /></Suspense> },
          { path: 'interview-prep/:sessionId', element: <InterviewSessionPage /> },
          { path: 'applications/new', element: <NewApplicationPage /> },
          { path: 'applications/:applicationId', element: <ApplicationDetailPage /> },
          { path: '*', element: <Navigate to="/app/dashboard" replace /> },
        ],
      },
    ],
  },
  { path: '*', element: <Navigate to="/" replace /> },
]);



