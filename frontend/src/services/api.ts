export const API_ORIGIN=(import.meta.env.VITE_API_URL||'').replace(/\/$/,'')
const BASE=`${API_ORIGIN}/api/v1`
export class ApiError extends Error{status:number;constructor(status:number,msg:string){super(msg);this.status=status}}
export function getAccess():string|null{return localStorage.getItem('sentinelops_access')}
export function getRefresh():string|null{return localStorage.getItem('sentinelops_refresh')}
export function setTokens(a:string,r?:string){localStorage.setItem('sentinelops_access',a);if(r)localStorage.setItem('sentinelops_refresh',r)}
export function clearTokens(){localStorage.removeItem('sentinelops_access');localStorage.removeItem('sentinelops_refresh')}
export function getWorkspaceId():string|null{return localStorage.getItem('sentinelops_workspace')}
export function setWorkspaceId(id:string){localStorage.setItem('sentinelops_workspace',id)}
let refreshing:Promise<string|null>|null=null
export async function refreshAccess():Promise<string|null>{
 if(refreshing)return refreshing
 refreshing=(async()=>{const rt=getRefresh();if(!rt)return null
  try{const r=await fetch(`${BASE}/auth/refresh`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({refresh_token:rt})})
   if(!r.ok){clearTokens();return null};const d=await r.json();setTokens(d.access_token,d.refresh_token);return d.access_token}catch{return null}})()
 const v=await refreshing;refreshing=null;return v}
export async function apiFetch(path:string,opts:RequestInit={},retried=false):Promise<Response>{
 const headers=new Headers(opts.headers||{});headers.set('Content-Type','application/json')
 const tok=getAccess();if(tok)headers.set('Authorization',`Bearer ${tok}`)
 let res:Response
 try{res=await fetch(`${BASE}${path}`,{...opts,headers})}catch(e){
  // Render free-tier cold start can drop the first request; retry GET once.
  if((opts.method||'GET')!=='GET'||retried)throw e
  await new Promise(r=>setTimeout(r,3000));return apiFetch(path,opts,true)}
 if([502,503,504].includes(res.status)&&(opts.method||'GET')==='GET'&&!retried){
  await new Promise(r=>setTimeout(r,3000));return apiFetch(path,opts,true)}
 if(res.status===401&&!retried){const nt=await refreshAccess();if(nt){return apiFetch(path,opts,true)}clearTokens();if(typeof window!=='undefined'&&!window.location.pathname.startsWith('/login'))window.location.href='/login';throw new ApiError(401,'Unauthorized')}
 return res}
export async function api<T>(path:string,opts:RequestInit={}):Promise<T>{
 const res=await apiFetch(path,opts);if(!res.ok){let m=`HTTP ${res.status}`;try{const j=await res.json();m=j.detail||m}catch{/* ignore */}throw new ApiError(res.status,m)}if(res.status===204)return undefined as T;return res.json() as Promise<T>}
export const get=<T,>(p:string)=>api<T>(p)
export const post=<T,>(p:string,b?:unknown)=>api<T>(p,{method:'POST',body:JSON.stringify(b??{})})
export const patch=<T,>(p:string,b?:unknown)=>api<T>(p,{method:'PATCH',body:JSON.stringify(b??{})})
export const del=<T,>(p:string)=>api<T>(p,{method:'DELETE'})
export async function download(path:string,filename:string){const res=await apiFetch(path);if(!res.ok)throw new ApiError(res.status,'Download failed');const blob=await res.blob();const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download=filename;a.click();URL.revokeObjectURL(url)}
export async function login(email:string,password:string){const d=await post<{access_token:string;refresh_token:string;user:unknown}>('/auth/login',{email,password});setTokens(d.access_token,d.refresh_token);return d}
export async function register(email:string,password:string,full_name:string){const d=await post<{access_token:string;refresh_token:string;user:unknown;workspace:{id:string;name:string}}>('/auth/register',{email,password,full_name});setTokens(d.access_token,d.refresh_token);if(d.workspace)setWorkspaceId(d.workspace.id);return d}
export function wsUrl(workspaceId:string):string{if(API_ORIGIN){const u=new URL(API_ORIGIN);const proto=u.protocol==='https:'?'wss':'ws';return `${proto}://${u.host}/api/v1/ws?token=${getAccess()||''}&workspace_id=${workspaceId}`}const proto=window.location.protocol==='https:'?'wss':'ws';const h=window.location.hostname;const host=(h==='localhost'||h==='127.0.0.1')?`${h}:8000`:window.location.host;return `${proto}://${host}/api/v1/ws?token=${getAccess()||''}&workspace_id=${workspaceId}`}
