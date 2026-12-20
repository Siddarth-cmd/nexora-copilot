import test from "node:test";
import assert from "node:assert/strict";
import { fieldsFrom, setupPath, preferences, records, basic } from "../src/features/workspace/careerFields.ts";
import { ensureCurrentSession, executeApiRequest } from "../src/lib/apiClientCore.ts";

test("profile requires a nonblank name", () => {
  const f = new FormData();
  f.set("full_name","   ");
  assert.throws(()=>fieldsFrom(f,basic),/full name/);
});
test("onboarding restores all five steps and sends completed profiles to dashboard", () => {
  assert.deepEqual([1,2,3,4,5,6].map(setupPath),["/onboarding/profile","/onboarding/preferences","/onboarding/resume","/onboarding/review","/onboarding/summary","/app/dashboard"]);
});
test("preferences preserve work modes and optional pay", () => {
  const f=new FormData();
  f.set("roles"," Web, Mobile , ");
  f.append("work_modes","Remote");
  f.append("work_modes","Hybrid");
  const prefs=fieldsFrom(f,preferences);
  assert.deepEqual(prefs.roles,["Web","Mobile"]);
  assert.deepEqual(prefs.work_modes,["Remote","Hybrid"]);
  assert.equal(prefs.compensation,null);
});
test("skills retain project links and project forms preserve contributions", () => {
  const f=new FormData();
  f.set("name","Example");
  f.append("projects","first");
  f.set("responsibilities","Design, Test");
  assert.deepEqual(fieldsFrom(f,records.skill).projects,["first"]);
  assert.deepEqual(fieldsFrom(f,records.project).responsibilities,["Design","Test"]);
});
test("account change, logout and obsolete requests cannot publish results", () => {
  assert.throws(()=>ensureCurrentSession("A","B"),{name:"AbortError"});
  assert.throws(()=>ensureCurrentSession("A",undefined),{name:"AbortError"});
  assert.throws(()=>ensureCurrentSession("A","A",AbortSignal.abort()),{name:"AbortError"});
  assert.doesNotThrow(()=>ensureCurrentSession("B","B"));
});
test("failed profile request preserves payload for a successful retry", async () => {
  const init={method:"PATCH",body:JSON.stringify({full_name:"Synthetic"})};
  const call=status=>executeApiRequest("/profile/me",init,{
    baseUrl:"http://localhost",getToken:async()=>undefined,
    fetchImpl:async(_,opts)=>new Response(opts.body,{status}),
  });
  await assert.rejects(call(503),{status:503});
  assert.deepEqual(await call(200),{full_name:"Synthetic"});
});
