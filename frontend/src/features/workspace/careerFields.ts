export type Spec = [key: string, label: string, kind?: string, required?: boolean];
export const steps = ['profile','preferences','resume','review','summary'];
export const sectionNames: Record<string,string> = {
  skill: 'Skills', project: 'Projects', experience: 'Experience',
  certification: 'Certifications', achievement: 'Achievements',
};
export const basic: Spec[] = [
  ['full_name','Full name','text',true], ['phone','Contact number','tel'],
  ['city','City'],['country','Country'],['headline','Professional headline'],
  ['summary','Professional summary','long'],['github','GitHub URL','url'],
  ['linkedin','LinkedIn URL','url'],['portfolio','Portfolio URL','url'],
];
export const academic: Spec[] = [
  ['institution','College or university'],['degree','Degree'],['branch','Branch or department'],
  ['semester','Current semester','number'],['batch_year','Expected graduation year','number'],
  ['cgpa','CGPA','number'],['grading_scale','Grading scale','number',true],
  ['backlogs','Active backlogs','number'],['academic_achievements','Academic achievements','list'],
  ['coursework','Relevant coursework','list'],
];
export const preferences: Spec[] = [
  ['roles','Target roles','list'],['industries','Preferred industries','list'],
  ['employment_types','Employment types','list'],['eligible_locations','Preferred locations','list'],
  ['authorization_countries','Countries where you can work without sponsorship','list'],
  ['available_from','Available from (YYYY-MM-DD)'],['work_modes','Preferred work modes','modes'],['available_work_modes','Work modes you can accept','modes'],['internship','Internship availability'],
  ['full_time','Full-time availability'],['relocation','Open to relocation','Yes|No|Flexible'],
  ['goals','Career goals','long'],['improvement','Areas to improve','list'],
  ['compensation','Expected compensation (optional)','number'],['currency','Currency code (e.g. INR)'],
  ['period','Pay period','Hour|Month|Year'],
];
const dates: Spec[] = [['start','Start date','date'],['end','End date','date']];
const evidence: Spec = ['evidence','Evidence reference'];
const work: Spec[] = [['technologies','Technologies','list'],['responsibilities','Your contributions','list'],
  ['achievements','Outcomes','list'],evidence];
export const records: Record<string,Spec[]> = {
  skill: [['name','Skill name','text',true],['category','Skill category'],
    ['proficiency','Self-assessed proficiency','Beginner|Intermediate|Advanced'],['projects','Related projects','projects'],evidence],
  project: [['name','Project title','text',true],['description','Description','long'],
    ['status','Project status'],['repository','Repository URL','url'],['demo','Live demo URL','url'],...dates,...work],
  experience: [['company','Organization','text',true],['position','Role','text',true],
    ['kind','Experience type'],['location','Location'],...dates,['ongoing','Ongoing','check'],...work],
  certification: [['name','Certification name','text',true],['issuer','Issuer'],['start','Issue date','date'],
    ['end','Expiry date','date'],['identifier','Credential identifier'],['credential','Credential URL','url'],evidence],
  achievement: [['name','Achievement title','text',true],['kind','Category'],['description','Description','long'],evidence],
};
export function fieldsFrom(form: FormData, specs: Spec[]) {
  const result: Record<string,unknown> = {};
  for (const [key,label,kind,required] of specs) {
    const v = String(form.get(key) ?? '').trim();
    if (required && !v) throw new Error('Enter ' + label.toLowerCase() + '.');
    result[key] = kind === 'list' ? v.split(',').map(item => item.trim()).filter(Boolean)
      : kind === 'modes' || kind === 'projects' ? form.getAll(key)
      : kind === 'check' ? form.has(key)
      : !v ? null : kind === 'number' ? Number(v) : v;
  }
  return result;
}

export function setupPath(step: number) {
  return steps[step-1] ? '/onboarding/' + steps[step-1] : '/app/dashboard';
}
