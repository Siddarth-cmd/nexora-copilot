import {LayoutDashboard,MessageSquare,BriefcaseBusiness,FileSearch,FileText,FolderKanban,ShieldCheck,CalendarDays,GraduationCap,Map,UserRound,Settings} from 'lucide-react';
export const navigation=[
 {name:'Dashboard',path:'/app/dashboard',icon:LayoutDashboard,group:'Workspace'},
 {name:'Career Copilot',path:'/app/copilot',icon:MessageSquare,group:'Workspace'},
 {name:'Job discovery',path:'/app/jobs',icon:BriefcaseBusiness,group:'Career'},
 {name:'Resume',path:'/app/resume',icon:FileSearch,group:'Career'},
 {name:'Resume Studio',path:'/app/studio',icon:FileText,group:'Career'},
 {name:'Applications',path:'/app/applications',icon:FolderKanban,group:'Career'},
 {name:'Approval Centre',path:'/app/approvals',icon:ShieldCheck,group:'Career'},
 {name:'Interview preparation',path:'/app/interview-prep',icon:GraduationCap,group:'Development'},
 {name:'Learning roadmap',path:'/app/roadmap',icon:Map,group:'Development'},
 {name:'Calendar',path:'/app/calendar',icon:CalendarDays,group:'Development'},
 {name:'Career profile',path:'/app/profile',icon:UserRound,group:'Account'},
 {name:'AI settings',path:'/app/ai',icon:Settings,group:'Account'},
];
