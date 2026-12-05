import {createContext,useContext,useEffect,useState,ReactNode,useCallback} from 'react'
import {get, getAccess, clearTokens, setWorkspaceId, getWorkspaceId} from '../services/api'
import type {User,Workspace} from '../types'
interface AuthCtx{user:User|null;workspaces:Workspace[];workspace:Workspace|null;role:string;loading:boolean;setWorkspace:(w:Workspace)=>void;refresh:()=>Promise<void>;logout:()=>void}
const Ctx=createContext<AuthCtx>({user:null,workspaces:[],workspace:null,role:'viewer',loading:true,setWorkspace:()=>{},refresh:async()=>{},logout:()=>{}})
export function AuthProvider({children}:{children:ReactNode}){
 const [user,setUser]=useState<User|null>(null);const [workspaces,setWorkspaces]=useState<Workspace[]>([]);const [workspace,setWorkspaceState]=useState<Workspace|null>(null);const [loading,setLoading]=useState(true)
 const refresh=useCallback(async()=>{if(!getAccess()){setLoading(false);return}try{const d=await get<{user:User;workspaces:Workspace[]}>('/auth/me');setUser(d.user);setWorkspaces(d.workspaces||[]);const cur=getWorkspaceId();const sel=d.workspaces?.find(x=>x.id===cur)||d.workspaces?.[0]||null;if(sel){setWorkspaceState(sel);setWorkspaceId(sel.id)}}catch{setUser(null)}finally{setLoading(false)}},[])
 useEffect(()=>{refresh()},[refresh])
 const setWorkspace=(ws:Workspace)=>{setWorkspaceState(ws);setWorkspaceId(ws.id)}
 const logout=()=>{clearTokens();setUser(null);setWorkspaceState(null);window.location.href='/login'}
 return <Ctx.Provider value={{user,workspaces,workspace,role:workspace?.role||'viewer',loading,setWorkspace,refresh,logout}}>{children}</Ctx.Provider>}
export const useAuth=()=>useContext(Ctx)
export function canWrite(role:string){return ['owner','admin','engineer'].includes(role)}
export function canAdmin(role:string){return ['owner','admin'].includes(role)}
export function isOwner(role:string){return role==='owner'}
