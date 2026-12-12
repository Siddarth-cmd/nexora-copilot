import React from 'react';
import { Link } from 'react-router-dom';
import {
  GraduationCap,
  ArrowRight,
  Briefcase,
  FileCheck,
  User
} from 'lucide-react';

export const LandingPage: React.FC = () => {
  return (
    <div className="min-h-screen bg-[#F5F6F4] text-slate-900 flex flex-col font-sans antialiased selection:bg-coral-500 selection:text-white">
      {/* 1. Cinematic Light Hero Section */}
      <section className="relative min-h-[90vh] flex flex-col justify-between overflow-hidden">
        {/* Real Non-AI Photography: Students collaborating around campus wooden table */}
        <div 
          className="absolute inset-0 bg-cover bg-[center_right] md:bg-center bg-no-repeat"
          style={{
            backgroundImage: `url('https://images.unsplash.com/photo-1522202176988-66273c2fd55f?auto=format&fit=crop&w=2400&q=85')`
          }}
        />

        {/* Directional Overlay: Pulled to the left-middle so students and center background are clearly visible */}
        <div className="absolute inset-0 bg-gradient-to-r from-[#FAF9F6] via-[#FAF9F6]/85 via-25% via-[#FAF9F6]/25 via-45% to-transparent pointer-events-none" />
        <div className="absolute inset-0 bg-gradient-to-t from-[#FAF9F6] via-transparent to-transparent md:hidden pointer-events-none" />

        {/* Minimal Light Top Navigation */}
        <header className="relative z-20 max-w-7xl w-full mx-auto px-6 md:px-14 py-7 flex items-center justify-between">
          {/* Prominent NEXORA Brand Identity */}
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-sm bg-[#162232] text-white flex items-center justify-center font-bold shadow-sm border border-slate-700/30">
              <GraduationCap className="w-5 h-5 text-coral-400" />
            </div>
            <div className="flex flex-col">
              <div className="flex items-center gap-2">
                <span className="font-display font-black text-2xl tracking-tight text-slate-900">
                  NEXORA
                </span>
                <span className="px-1.5 py-0.5 rounded-sm bg-coral-50 border border-coral-200/80 text-coral-700 font-mono text-[10px] font-bold uppercase tracking-wider">
                  Co-pilot
                </span>
              </div>
              <span className="text-[11px] text-slate-500 font-medium tracking-wide">
                Universal Career &amp; Placement Intelligence
              </span>
            </div>
          </div>

          <nav className="flex items-center gap-6 text-xs md:text-sm font-semibold tracking-wide">
            <a 
              href="#capabilities" 
              className="text-white hover:text-coral-400 transition-colors drop-shadow-md relative py-1 after:absolute after:bottom-0 after:left-0 after:w-full after:h-0.5 after:bg-coral-500"
            >
              Platform
            </a>
            <Link 
              to="/login" 
              className="px-4 py-2 rounded-md bg-white/20 hover:bg-white/30 text-white font-bold uppercase tracking-wider text-xs border border-white/50 backdrop-blur-md shadow-sm transition-all drop-shadow-sm"
            >
              Sign In
            </Link>
          </nav>
        </header>

        {/* Hero Content (Clean Left-Aligned Editorial + Floating Live Opportunity Badges on the Right) */}
        <div className="relative z-20 max-w-7xl w-full mx-auto px-6 md:px-14 py-12 md:py-16 flex-1 flex items-center justify-between">
          {/* Left Text Column: Seamlessly breathes on canvas with no clunky box */}
          <div className="max-w-xl space-y-6">
            <h1 className="font-display text-4xl sm:text-5xl md:text-[50px] font-bold tracking-tight text-slate-900 leading-[1.12]">
              Your placement journey, <br />
              <span className="text-slate-700 font-semibold">organised and moving forward.</span>
            </h1>

            {/* Concise Value Subtitle */}
            <p className="text-sm sm:text-base text-slate-600 font-normal leading-relaxed max-w-lg">
              Set up your academic profile, review facts extracted from your resume, and track applications from your first shortlist to an offer.
            </p>

            {/* Sharp, Clean Action Buttons */}
            <div className="pt-2 flex flex-wrap items-center gap-4">
              <Link to="/signup">
                <button className="px-7 py-3.5 bg-coral-500 hover:bg-coral-600 text-white text-xs sm:text-sm font-bold uppercase tracking-wider rounded-md shadow-card hover:shadow-float transition-all flex items-center gap-2">
                  <span>Create account</span>
                  <ArrowRight className="w-4 h-4" />
                </button>
              </Link>
              <Link to="/login">
                <button className="px-7 py-3.5 bg-white/90 hover:bg-white text-slate-800 text-xs sm:text-sm font-bold uppercase tracking-wider rounded-md border border-slate-300 shadow-sm backdrop-blur-sm transition-all">
                  Sign In
                </button>
              </Link>
            </div>
          </div>

        </div>
      </section>

      {/* 2. Core Capabilities Strip (Clean White Cards, rounded-md) */}
      <section id="capabilities" className="py-16 bg-[#F5F6F4] border-t border-slate-200 px-6 md:px-14">
        <div className="max-w-7xl mx-auto space-y-10">
          <h2 className="font-display text-2xl font-bold text-slate-900 sm:text-3xl">Your placement workspace</h2>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            {[
              { icon: User, title: 'Academic profile', detail: 'Keep your graduation year, department, CGPA and eligible locations in one place.' },
              { icon: FileCheck, title: 'Resume review', detail: 'Upload a PDF or DOCX and confirm or correct the facts Nexora extracts.' },
              { icon: Briefcase, title: 'Application tracker', detail: 'Save postings, track deadlines and stages, and keep a history of your notes.' },
            ].map(({ icon: Icon, title, detail }) => (
              <div key={title} className="space-y-3 rounded-md border border-slate-200 bg-white p-5">
                <Icon className="h-5 w-5 text-coral-600" />
                <h3 className="text-sm font-bold text-slate-900">{title}</h3>
                <p className="text-sm leading-relaxed text-slate-600">{detail}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* 3. Action Banner */}
      <section className="py-14 bg-[#F5F6F4] border-t border-slate-200 px-6 md:px-14">
        <div className="max-w-5xl mx-auto flex flex-col md:flex-row items-center justify-between gap-6 bg-white border border-slate-200/90 rounded-md p-8 shadow-subtle">
          <div className="space-y-1 text-center md:text-left">
            <h3 className="font-display text-xl sm:text-2xl font-bold text-slate-900 tracking-tight">
              Ready to organise your placement season?
            </h3>
            <p className="text-xs sm:text-sm text-slate-600">
              Start with your baseline profile or sign in to continue your active pipeline.
            </p>
          </div>

          <div className="flex items-center gap-3 shrink-0">
            <Link to="/login">
              <button className="px-6 py-2.5 bg-slate-100 hover:bg-slate-200 text-slate-800 text-xs sm:text-sm font-bold uppercase tracking-wider rounded-sm border border-slate-300 transition-all">
                Sign In
              </button>
            </Link>
            <Link to="/signup">
              <button className="px-6 py-2.5 bg-coral-500 hover:bg-coral-600 text-white text-xs sm:text-sm font-bold uppercase tracking-wider rounded-sm shadow-sm transition-all flex items-center gap-2">
                <span>Start</span>
                <ArrowRight className="w-3.5 h-3.5" />
              </button>
            </Link>
          </div>
        </div>
      </section>

      {/* 5. Clean Light Footer */}
      <footer className="py-6 px-6 md:px-14 bg-[#FAF9F6] border-t border-slate-200 text-xs text-slate-500 flex flex-col sm:flex-row items-center justify-between gap-4">
        <div className="flex items-center gap-2">
          <GraduationCap className="w-4 h-4 text-coral-500" />
          <span className="font-display font-bold text-slate-900">NEXORA</span>
          <span>© 2026</span>
          <span className="text-slate-400">•</span>
          <span>Placement &amp; Career Co-pilot</span>
        </div>
        <div className="flex items-center gap-6">
          <Link to="/login" className="hover:text-slate-900 transition-colors">Sign In</Link>
          <Link to="/signup" className="hover:text-slate-900 transition-colors">Create Account</Link>
        </div>
      </footer>
    </div>
  );
};
