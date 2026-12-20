import assert from 'node:assert/strict';
import test from 'node:test';
import {order,changes,downloadable,matchesProposal} from '../src/features/resume-studio/editor.ts';
import {executeApiRequest} from '../src/lib/apiClientCore.ts';
test('section order preserves parent and child',()=>assert.deepEqual(order([{section:'A',n:1},{section:'A',n:2},{section:'B',n:3}],['B','A']).map(b=>b.n),[3,1,2]));
test('save omits immutable evidence',()=>assert(!('ref' in changes([{ref:'unsafe',text:'a'}])[0])));
for(const [label,args] of [['edit',[true,true,1,1]],['old',[true,false,2,1]],['draft',[false,false,1,1]]])test(label+' prevents download',()=>assert.equal(downloadable(...args),false));
test('approved head enables download',()=>assert(downloadable(true,false,1,1)));
test('binary downloads preserve bytes',async()=>{const blob=await executeApiRequest('/export',{}, {baseUrl:'https://example.test',getToken:async()=>null,fetchImpl:async()=>new Response('PDF',{headers:{'content-type':'application/pdf'}})});assert.equal(await blob.text(),'PDF')});

const current={key:'summary',version:2,previous:'Built tools.'};
for(const [label,delta] of [['version',{version:1}],['scope',{key:'closing'}],['text',{previous:'Old'}],['valid',{}]]){
 test('check regeneration '+label,()=>assert.equal(matchesProposal({...current,...delta},{key:'summary',text:'Built tools.'},2),label==='valid'));
}
