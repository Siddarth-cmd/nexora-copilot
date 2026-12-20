import { apiFetch } from './api';

const base = '/api/v1/interviews';
export type Mode = 'general'|'technical'|'hr'|'behavioral'|'project'|'resume'|'job'|'coding'|'mixed'|'weakness';
export type Status = 'draft'|'in_progress'|'paused'|'completed'|'abandoned';
export type Config = { mode:Mode;role:string;experience:string;difficulty:string;topics:string[];minutes:number;questions:number;requested_questions?:number;feedback:'practice'|'simulation';assist:boolean;job_id?:string;application_id?:string;event_id?:string;retry_session_id?:string;retry_question_id?:string };
export type Execution = { actual:string;model?:string;reason?:string;outcome?:string;validation?:string };
export type Question = { id:string;topic:string;kind:string;difficulty:string;text:string;selection_reason:string;target_difficulty:string;bank_version:string;generation:Execution;constraints?:string;example_input?:string;example_output?:string;evidence:{id:string;revision:number;type:string;label:string}[];requirements:{value:string;group:string}[] };
export type Answer = {question_id:string;answer:string;code:string;language:'Python'|'Java'|'JavaScript'|null;skip:boolean};
export type Evaluation = {score:number|null;method:string;dimensions:Record<string,number>;hits:{concept:string;excerpt:string}[];missing:string[];misconceptions:string[];manual_review:boolean;limitations:string[];reference_outline:string[];recommendations:string[];execution:Execution;provider_observations?:{concept:string;excerpt:string}[]};
export type Turn = {id:string;ordinal:number;question:Question;response:Answer;evaluation:Evaluation|null;created_at:string};
export type Topic = {attempts:number;scores:number[];average:number|null;missing?:string[];misconceptions?:string[]};
export type Recommendation = {topic:string;concepts:string[];done:boolean};
export type Report = {average:number|null;scored_answers:number;answers:number;topics:Record<string,Topic>;strengths:string[];weaknesses:string[];difficulty:Record<string,number>;recommendations:Recommendation[];limitations:string[]};
export type Summary = {id:string;status:Status;config:Config;created_at:string;updated_at:string;revision:number;report:Report|null};
export type Session = Summary & {context:{job_id?:string;job_title?:string;company?:string;application_id?:string;event_id?:string;academic_branch?:string;degree?:string;evidence_count:number;topics:string[];preparation_summary:string};current_question:Question|null;draft:Partial<Answer>;turns:Turn[];elapsed_seconds:number;remaining_questions:number;recommendations:Recommendation[]};
export type Analytics = {count:number;completed:number;incomplete:number;average:number|null;recent_scores:number[];trend:string;mode_performance:Record<string,{completed:number;scored:number;average:number|null}>;topics:Record<string,Topic>;difficulty:Record<string,number>;modes:Record<string,number>;misconceptions:Record<string,number>;practice_last_7_days:number;recommendations:Recommendation[]};
export const getInterviewOptions = (signal?:AbortSignal)=>apiFetch<{modes:Record<Mode,string>;topics:string[]}>(base+'/options',{signal});
export const listInterviews = (signal?:AbortSignal)=>apiFetch<Summary[]>(base,{signal});
export const interviewAnalytics = (signal?:AbortSignal)=>apiFetch<Analytics>(base+'/analytics',{signal});
export const getInterview = (id:string,signal?:AbortSignal)=>apiFetch<Session>(base+'/'+id,{signal});
export const createInterview = (config:Config,request_id:string)=>apiFetch<Session>(base,{method:'POST',body:JSON.stringify({...config,request_id})});
export const interviewCommand = (session:Session,path:string,body:Record<string,unknown>,method='POST')=>apiFetch<Session>(base+'/'+session.id+'/'+path,{method,body:JSON.stringify({...body,revision:session.revision})});
export const scheduleInterview = (session:Session,time:string,timezone:string)=>apiFetch<{id:string;practice_session_id:string}>(base+'/'+session.id+'/schedule',{method:'POST',body:JSON.stringify({revision:session.revision,time,timezone})});

