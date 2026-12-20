import {lazy} from 'react';
export const LandingPage=lazy(()=>import('../features/landing/LandingPage').then(m=>({default:m.LandingPage})));
export const ResumeStudioPage=lazy(()=>import('../features/resume-studio/ResumeStudioPage').then(m=>({default:m.ResumeStudioPage})));
export const AssistantPage=lazy(()=>import('../features/assistant/AssistantPage').then(m=>({default:m.AssistantPage})));
export const InterviewPrepPage=lazy(()=>import('../features/interview/InterviewPrepPage').then(m=>({default:m.InterviewPrepPage})));
