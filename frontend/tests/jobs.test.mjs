import test from 'node:test';
import assert from 'node:assert/strict';
import {visible,safeLink} from '../src/features/workspace/jobFilters.ts';
const item={job:{title:'Junior Developer',mode:'Remote',location:'India',employment:'Internship'},saved:true,result:{score:80,eligibility:'Uncertain'}};
for(const [k,v] of Object.entries({keyword:'developer',mode:'remote',location:'INDIA',employment:'intern',score:'80',eligibility:'Uncertain',saved:'yes'})){
 test('filter '+k,()=>assert.deepEqual(visible([item],{[k]:v}),[item]));
}
test('exclude stale results',()=>assert.deepEqual(visible([{...item,result:null}],{score:'1'}),[]));
test('untrusted links',()=>{for(const s of ['javascript:alert(1)','https://name@example.com','file:///path'])assert.equal(safeLink(s),null)});
