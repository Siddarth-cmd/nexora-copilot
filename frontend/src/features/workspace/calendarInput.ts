const formText=(form:FormData,key:string)=>String(form.get(key)??'').trim();
export function eventInput(form:FormData) {
  const date=formText(form,'date'), time=formText(form,'time'), zone=formText(form,'timezone');
  // Resolve the selected IANA timezone to the offset at the chosen local date.
  let start=date;
  if(time) {
    const target=Date.parse(date+'T'+time+':00Z');
    let estimate=target;
    for(let i=0;i<3;i++){
      const parts=new Intl.DateTimeFormat('en-GB',{timeZone:zone,year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',second:'2-digit',hourCycle:'h23'}).formatToParts(new Date(estimate));
      const get=(key:string)=>parts.find(x=>x.type===key)?.value??'00';
      const observed=Date.parse(get('year')+'-'+get('month')+'-'+get('day')+'T'+get('hour')+':'+get('minute')+':'+get('second')+'Z');
      estimate+=target-observed;
    }
    const offset=(target-estimate)/60000;
    start=date+'T'+time+':00'+(offset>=0?'+':'-')+String(Math.floor(Math.abs(offset)/60)).padStart(2,'0')+':'+String(Math.abs(offset)%60).padStart(2,'0');
  }
  return {title:formText(form,'title'),kind:formText(form,'kind'),start,timezone:zone,all_day:!time,duration:Number(formText(form,'duration')),mode:formText(form,'mode'),meeting_url:formText(form,'meeting_url')||null,location:formText(form,'location'),interviewer:formText(form,'interviewer'),notes:formText(form,'notes'),outcome:formText(form,'outcome'),status:formText(form,'status')};
}

type TimedEvent={id:string;title:string;start:string;duration:number;all_day:boolean;status:string};
export function overlappingEvents(events:TimedEvent[]) {
  const timed=events.filter(e=>e.status==='scheduled'&&!e.all_day&&Number.isFinite(Date.parse(e.start))&&e.duration>0)
    .map(e=>({...e,from:Date.parse(e.start),to:Date.parse(e.start)+e.duration*60000}))
    .sort((a,b)=>a.from-b.from);
  const overlaps:{first:TimedEvent;second:TimedEvent}[]=[];
  for(let i=0;i<timed.length;i++){
    for(let j=i+1;j<timed.length&&timed[j].from<timed[i].to;j++)overlaps.push({first:timed[i],second:timed[j]});
  }
  return overlaps;
}
