export const API_ORIGIN=(import.meta.env.VITE_API_URL||'').replace(/\/+$/,'').replace(/\/api\/v1$/,'')
const BASE=`${API_ORIGIN}/api/v1`
export class ApiError extends Error{status:number;constructor(status:number,msg:string){super(msg);this.status=status}}
export function getAccess():string|null{try{return localStorage.getItem('sentinelops_access')}catch{return null}}
export function getRefresh():string|null{try{return localStorage.getItem('sentinelops_refresh')}catch{return null}}
export function setTokens(a:string,r?:string){localStorage.setItem('sentinelops_access',a);if(r)localStorage.setItem('sentinelops_refresh',r)}
export function clearTokens(){localStorage.removeItem('sentinelops_access');localStorage.removeItem('sentinelops_refresh');localStorage.removeItem('sentinelops_workspace')}
export function getWorkspaceId():string|null{try{return localStorage.getItem('sentinelops_workspace')}catch{return null}}
export function setWorkspaceId(id:string){localStorage.setItem('sentinelops_workspace',id)}
// Endpoints where a 401 is a normal answer (bad credentials, expired invite
// session check, public page), not an expired access token: never try to
// refresh-and-redirect for these, or the real error is masked as
// "Unauthorized" and the user is bounced to /login losing their place.
const NO_AUTH_REDIRECT=/^\/auth\/(login|register|refresh|forgot-password|reset-password|verify-email)\b|^\/(public|invites)\//
let refreshing:Promise<string|null>|null=null
export async function refreshAccess():Promise<string|null>{
 if(refreshing)return refreshing
 refreshing=(async()=>{const rt=getRefresh();if(!rt)return null
  try{const r=await fetch(`${BASE}/auth/refresh`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({refresh_token:rt})})
   if(!r.ok){if(r.status===401||r.status===403)clearTokens();return null}
   const d=await r.json();if(!d.access_token)return null;setTokens(d.access_token,d.refresh_token);return d.access_token as string}catch{return null}})()
 try{return await refreshing}finally{refreshing=null}}
const TIMEOUT_MS=90000 // Render free tier can take ~60s to wake.
async function fetchWithTimeout(url:string,opts:RequestInit):Promise<Response>{
 const ctl=new AbortController();const timer=setTimeout(()=>ctl.abort(),TIMEOUT_MS)
 const onAbort=()=>ctl.abort();opts.signal?.addEventListener('abort',onAbort)
 try{return await fetch(url,{...opts,signal:ctl.signal})}
 catch(e){if(ctl.signal.aborted&&!opts.signal?.aborted)throw new ApiError(0,'Request timed out — the server may still be waking up. Please retry.');throw e}
 finally{clearTimeout(timer);opts.signal?.removeEventListener('abort',onAbort)}}
interface RetryState{cold:boolean;auth:boolean}
export async function apiFetch(path:string,opts:RequestInit={},state:RetryState={cold:false,auth:false}):Promise<Response>{
 const headers=new Headers(opts.headers||{})
 if(opts.body!=null&&!headers.has('Content-Type'))headers.set('Content-Type','application/json')
 const tok=getAccess();if(tok&&!headers.has('Authorization'))headers.set('Authorization',`Bearer ${tok}`)
 const method=(opts.method||'GET').toUpperCase()
 let res:Response
 try{res=await fetchWithTimeout(`${BASE}${path}`,{...opts,headers})}catch(e){
  // Render free-tier cold start can drop the first request; retry GET once.
  // Cold-start and auth retries are tracked separately so a 502-then-401
  // sequence still gets its token refresh.
  if(method!=='GET'||state.cold||(e instanceof ApiError&&e.status===0))throw e
  await new Promise(r=>setTimeout(r,3000));return apiFetch(path,opts,{...state,cold:true})}
 if([502,503,504].includes(res.status)&&method==='GET'&&!state.cold){
  await new Promise(r=>setTimeout(r,3000));return apiFetch(path,opts,{...state,cold:true})}
 if(res.status===401&&!state.auth&&!NO_AUTH_REDIRECT.test(path)){
  const nt=await refreshAccess()
  if(nt)return apiFetch(path,opts,{...state,auth:true})
  clearTokens()
  if(typeof window!=='undefined'&&!window.location.pathname.startsWith('/login')){
   const next=encodeURIComponent(window.location.pathname+window.location.search)
   window.location.href=`/login?next=${next}`}
  throw new ApiError(401,'Session expired — please sign in again')}
 return res}
export function formatDetail(detail:unknown,status:number):string{
 if(typeof detail==='string'&&detail)return detail
 // FastAPI 422s return detail as an array of {loc,msg,type} objects.
 if(Array.isArray(detail)){const msgs=detail.map((d:any)=>{const field=Array.isArray(d?.loc)?d.loc.filter((x:unknown)=>x!=='body').join('.'):'';return field?`${field}: ${d?.msg||'invalid'}`:(d?.msg||'Invalid value')});if(msgs.length)return msgs.join('; ')}
 if(detail&&typeof detail==='object'&&typeof (detail as any).message==='string')return (detail as any).message
 return `HTTP ${status}`}
export async function api<T>(path:string,opts:RequestInit={}):Promise<T>{
 const res=await apiFetch(path,opts)
 if(!res.ok){let m=`HTTP ${res.status}`;try{const j=await res.json();m=formatDetail(j.detail,res.status)}catch{/* non-JSON error body */}throw new ApiError(res.status,m)}
 if(res.status===204)return undefined as T
 return res.json() as Promise<T>}
export const get=<T,>(p:string)=>api<T>(p)
export const post=<T,>(p:string,b?:unknown)=>api<T>(p,{method:'POST',body:JSON.stringify(b??{})})
export const patch=<T,>(p:string,b?:unknown)=>api<T>(p,{method:'PATCH',body:JSON.stringify(b??{})})
export const del=<T,>(p:string)=>api<T>(p,{method:'DELETE'})
export async function download(path:string,filename:string){const res=await apiFetch(path);if(!res.ok)throw new ApiError(res.status,'Download failed');const blob=await res.blob();const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download=filename;document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000)}
export async function login(email:string,password:string){const d=await post<{access_token:string;refresh_token:string;user:unknown}>('/auth/login',{email:email.trim(),password});setTokens(d.access_token,d.refresh_token);return d}
export async function register(email:string,password:string,full_name:string){const d=await post<{access_token:string;refresh_token:string;user:unknown;workspace:{id:string;name:string}}>('/auth/register',{email:email.trim(),password,full_name:full_name.trim()});setTokens(d.access_token,d.refresh_token);if(d.workspace)setWorkspaceId(d.workspace.id);return d}
export async function copyText(text:string):Promise<boolean>{try{await navigator.clipboard.writeText(text);return true}catch{return false}}
export function wsUrl(workspaceId:string):string{
 const q=`token=${encodeURIComponent(getAccess()??'')}&workspace_id=${encodeURIComponent(workspaceId)}`
 if(API_ORIGIN){const u=new URL(API_ORIGIN);const proto=u.protocol==='https:'?'wss':'ws';return `${proto}://${u.host}/api/v1/ws?${q}`}
 const proto=window.location.protocol==='https:'?'wss':'ws';const h=window.location.hostname;const host=(h==='localhost'||h==='127.0.0.1')?`${h}:8000`:window.location.host;return `${proto}://${host}/api/v1/ws?${q}`}
