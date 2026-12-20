import test from 'node:test';
import assert from 'node:assert/strict';
import {eventInput,overlappingEvents} from '../src/features/workspace/calendarInput.ts';
function form(date,time,zone){
 const f=new FormData();for(const [k,v] of Object.entries({date,time,timezone:zone,title:'Synthetic event',duration:'45',kind:'Technical interview',status:'scheduled'}))f.set(k,v);return f;
}
test('Kolkata input retains half-hour offset',()=>assert.equal(eventInput(form('2027-01-04','10:00','Asia/Kolkata')).start,'2027-01-04T10:00:00+05:30'));
test('all-day date does not convert to UTC timestamp',()=>{const event=eventInput(form('2027-01-04','','Asia/Kolkata'));assert.equal(event.start,'2027-01-04');assert.equal(event.all_day,true);});
test('seasonal timezone offset changes',()=>{assert.match(eventInput(form('2027-01-04','10:00','America/New_York')).start,/-05:00$/);assert.match(eventInput(form('2027-07-04','10:00','America/New_York')).start,/-04:00$/);});

test('overlaps compare absolute timestamps and exclude cancelled or adjacent events',()=>{
 const make=(id,start,status='scheduled')=>({id,title:id,start,duration:30,status,all_day:false});
 const events=[make('one','2027-01-04T10:00:00+05:30'),make('two','2027-01-04T04:45:00Z'),make('adjacent','2027-01-04T05:15:00Z'),make('cancelled','2027-01-04T04:40:00Z','cancelled')];
 assert.deepEqual(overlappingEvents(events).map(x=>[x.first.id,x.second.id]),[['one','two']]);
});
