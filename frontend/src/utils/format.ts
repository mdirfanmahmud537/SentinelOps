export function fmtMs(v?:number|null):string{return v==null?'—':`${Math.round(v)} ms`}
export function fmtPct(v?:number|null,digits=1):string{return v==null?'—':`${v.toFixed(digits)}%`}
export function fmtDuration(s?:number|null):string{if(s==null)return '—';if(s<60)return `${s}s`;if(s<3600)return `${Math.floor(s/60)}m ${s%60}s`;return `${(s/3600).toFixed(1)}h`}
export function fmtDate(d?:string|null):string{if(!d)return '—';try{return new Date(d).toLocaleString()}catch{return d}}
export function fmtTime(d?:string|null):string{if(!d)return '—';try{return new Date(d).toLocaleTimeString()}catch{return d}}
export function statusColor(s:string):string{return s==='up'||s==='online'||s==='resolved'?'text-emerald-400':s==='down'||s==='critical'?'text-red-400':s==='degraded'||s==='high'||s==='warning'?'text-amber-400':'text-slate-400'}
export function initials(name:string):string{return name.split(' ').map(x=>x[0]).slice(0,2).join('').toUpperCase()}
