import test from 'node:test';
import assert from 'node:assert/strict';
import {requiresDecision,bulkCandidates,visibleFacts} from '../src/features/workspace/resumeReview.ts';
const item=(relation,status='pending_confirmation',resume_id='one')=>({source_ref:{relation,resume_id},status});
test('explicit decisions required for conflicts and likely duplicates',()=>{
 for(const relation of ['possible','conflict','profile_conflict'])assert.equal(requiresDecision(item(relation)),true);
});
test('accepted correction needs normal reconfirmation',()=>assert.equal(requiresDecision({...item('conflict'),decisions:[{action:'accept'}]}),false));
test('bulk review excludes duplicates, conflicts and closed records',()=>{
 const fresh=item('new');
 assert.deepEqual(bulkCandidates([fresh,item('possible'),item('conflict'),item('new','archived'),item('new','confirmed')]),[fresh]);
});
test('archive and version filters stay independent',()=>{
 const prior=item('new','archived'),next=item('new','confirmed','two');
 assert.deepEqual(visibleFacts([prior,next],'one',true),[prior]);
 assert.deepEqual(visibleFacts([prior,next],'two',false),[next]);
 assert.deepEqual(visibleFacts([prior,next],'one',false),[]);
});
