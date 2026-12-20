import test from 'node:test';
import assert from 'node:assert/strict';
import {isActiveDestination,decodeFrame,inApplicationPeriod} from '../src/lib/designUtils.ts';
test('route highlight follows exact and nested paths',()=>{assert.equal(isActiveDestination('/app/jobs/record','/app/jobs'),true);assert.equal(isActiveDestination('/app/jobs','/app/jobs'),true);assert.equal(isActiveDestination('/app/jobs-other','/app/jobs'),false);});
test('root navigation active only at root',()=>{assert.equal(isActiveDestination('/','/'),true);assert.equal(isActiveDestination('/jobs','/'),false);});
test('decode settles from left to right with stable character count',()=>{assert.equal(decodeFrame('NEXORA',0,()=>'*'),'******');assert.equal(decodeFrame('NEXORA',.5,()=>'*'),'NEX***');assert.equal(decodeFrame('NEXORA',1,()=>'*'),'NEXORA');});
test('decode preserves whitespace',()=>assert.equal(decodeFrame('A B',0,()=>'*'),'* *'));
test('application period filters actual update timestamps at inclusive boundary',()=>{const now=Date.parse('2026-12-19T00:00:00Z');assert.equal(inApplicationPeriod('2026-12-12T00:00:00Z','7',now),true);assert.equal(inApplicationPeriod('2026-12-11T23:59:59Z','7',now),false);assert.equal(inApplicationPeriod('2025-01-01T00:00:00Z','all',now),true);});
