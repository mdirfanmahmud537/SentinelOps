import {createContext,useContext,useEffect,useState,ReactNode,useCallback} from 'react'
import {useQueryClient} from '@tanstack/react-query'
import {get,post,getAccess,getRefresh,clearTokens,setWorkspaceId,getWorkspaceId,ApiError} from '../services/api'
import type {User,Workspace} from '../types'
interface AuthCtx{user:User|null;workspaces:Workspace[];workspace:Workspace|null;role:string;loading:boolean;authError:string;setWorkspace:(w:Workspace)=>void;refresh:()=>Promise<void>;logout:()=>void}
const Ctx=createContext<AuthCtx>({user:null,workspaces:[],workspace:null,role:'viewer',loading:true,authError:'',setWorkspace:()=>{},refresh:async()=>{},logout:()=>{}})
export function AuthProvider({children}:{children:ReactNode}){
 const [user,setUser]=useState<User|null>(null);const [workspaces,setWorkspaces]=useState<Workspace[]>([]);const [workspace,setWorkspaceState]=useState<Workspace|null>(null);const [loading,setLoading]=useState(true);const [authError,setAuthError]=useState('')
 const qc=useQueryClient()
 const refresh=useCallback(async()=>{
  if(!getAccess()){setUser(null);setWorkspaces([]);setWorkspaceState(null);setAuthError('');setLoading(false);return}
  try{const d=await get<{user:User;workspaces:Workspace[]}>('/auth/me');setUser(d.user);setWorkspaces(d.workspaces||[]);setAuthError('')
   const cur=getWorkspaceId();const sel=d.workspaces?.find(x=>x.id===cur)||d.workspaces?.[0]||null
   setWorkspaceState(sel);if(sel)setWorkspaceId(sel.id)}
  catch(e){
   // A 401 here means the session is really gone (apiFetch already tried
   // refresh + redirect). A network/5xx failure must not silently log the
   // user out: keep the tokens and surface a retryable error instead.
   if(e instanceof ApiError&&e.status===401){setUser(null);setWorkspaces([]);setWorkspaceState(null)}
   else setAuthError(e instanceof Error?e.message:'Could not reach the server')}
  finally{setLoading(false)}},[])
 useEffect(()=>{refresh()},[refresh])
 const setWorkspace=(ws:Workspace)=>{setWorkspaceState(ws);setWorkspaceId(ws.id)}
 const logout=useCallback(()=>{
  const rt=getRefresh()
  // Best-effort server-side revocation; never block local sign-out on it.
  if(rt)post('/auth/logout',{refresh_token:rt}).catch(()=>{})
  clearTokens();setUser(null);setWorkspaces([]);setWorkspaceState(null);setAuthError('')
  qc.clear() // drop the previous user's cached workspace data
  window.location.href='/login'},[qc])
 return <Ctx.Provider value={{user,workspaces,workspace,role:workspace?.role||'viewer',loading,authError,setWorkspace,refresh,logout}}>{children}</Ctx.Provider>}
export const useAuth=()=>useContext(Ctx)
export function canWrite(role:string){return ['owner','admin','engineer'].includes(role)}
export function canAdmin(role:string){return ['owner','admin'].includes(role)}
export function isOwner(role:string){return role==='owner'}
