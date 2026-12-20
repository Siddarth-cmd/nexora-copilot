export type Job = Record<string,string|number|string[]|null>;
export type Match = {
  score:number|null; eligibility:string; calculated:string;algorithm:string;
  components:{name:string;score:number;weight:number;reason:string}[];
  checks:{criterion:string;need:string;actual:string;status:string;reason:string;gap?:number;evidence?:{years:number;kind?:string;focus?:string;missing_dates:string[];references:{id:string;revision:number;category:string;excerpt:string}[]}}[];
  evidence:{skill:string;group:string;references:{id:string;revision:number;source:string;type:string;label:string}[]}[];
  preferences?:{field:string;value:string;aligned:boolean}[];
  related?:{topic:string;field:string;excerpt:string;id:string;revision:number;type:string}[];
  gaps:{name:string;group:string;action:string;reason:string}[];
};
export type Requirement={id:string;category:string;value:string|number;classification:string;excerpt?:string;source_type:string;revision:number;status?:string;removed_at?:string};
export type Row={requirements?:Requirement[];id:string;job:Job;source:string;saved:boolean;archived:boolean;state:string;result?:Match;revision:number;stale:boolean;application_id?:string};
export function visible(rows:Row[], filters:Record<string,string>){
 return rows.filter(r=>Object.entries(filters).every(([k,v])=>{
   if(!v)return true;
   if(k==='saved')return r.saved;
   if(k==='eligibility')return r.result?.eligibility===v;
   if(k==='score')return (r.result?.score??-1)>=Number(v);
   const value=k==='keyword'?Object.values(r.job).join(' '):r.job[k];
   return String(value??'').toLowerCase().includes(v.trim().toLowerCase());
 }));
}
export function safeLink(value:unknown){
 try{const u=new URL(String(value));return u.protocol==='https:'&&!u.username&&!u.password?u.href:null}catch{return null}
}
