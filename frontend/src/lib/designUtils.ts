export function isActiveDestination(pathname:string,path:string){
 return path==='/'?pathname==='/':pathname===path||pathname.startsWith(path+'/');
}
export function decodeFrame(text:string,progress:number,glyph:()=>string){
 return Array.from(text,(char,i)=>char===' '||i<progress*text.length?char:glyph()).join('');
}
export function inApplicationPeriod(updated:string,period:string,now:number){
 return period==='all'||Date.parse(updated)>=now-Number(period)*86400000;
}
