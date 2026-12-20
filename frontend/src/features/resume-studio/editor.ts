export type Block={key:string;section:string;text:string;original:string;optional:boolean;visible:boolean;decision:string;ref:{source:string;type?:string;revision?:number;excerpt?:string;id?:string;supports?:string[]}};
export type Content={blocks:Block[];mode:string;model?:string;template:string;size:number;kind:string;note:string;missing:string[];requirements:string[]};
export function order(blocks:Block[],sections:string[]){
 return [...blocks].sort((a,b)=>sections.indexOf(a.section)-sections.indexOf(b.section));
}
export function changes(blocks:Block[]){
 return blocks.map(({key,text,visible,decision})=>({key,text,visible,decision}));
}
export function downloadable(approved:boolean,dirty:boolean,head:number,current:number){
 return approved&&!dirty&&head===current;
}

export function matchesProposal(p:{key:string;version:number;previous:string},b:{key:string;text:string},version:number){
 return p.key===b.key&&p.version===version&&p.previous===b.text
}
