import {createContext,useContext,useState,ReactNode,useEffect} from 'react'
import {getLang,t,Lang} from '../i18n'
interface AppCtx{lang:Lang;setLang:(l:Lang)=>void;theme:'dark'|'light';toggleTheme:()=>void;tr:(k:string)=>string;toast:(msg:string,type?:'ok'|'err')=>void;toasts:{id:number;msg:string;type:string}[]}
const Ctx=createContext<AppCtx>({lang:'en',setLang:()=>{},theme:'dark',toggleTheme:()=>{},tr:(k)=>k,toast:()=>{},toasts:[]})
export function AppProvider({children}:{children:ReactNode}){
 const [lang,setLangState]=useState<Lang>(getLang());const [theme,setTheme]=useState<'dark'|'light'>(()=>{try{return localStorage.getItem('sentinelops_theme')==='light'?'light':'dark'}catch{return 'dark'}});const [toasts,setToasts]=useState<{id:number;msg:string;type:string}[]>([])
 useEffect(()=>{document.documentElement.classList.toggle('dark',theme==='dark');document.documentElement.classList.toggle('light',theme==='light');try{localStorage.setItem('sentinelops_theme',theme)}catch{/* private mode */}},[theme])
 useEffect(()=>{document.documentElement.lang=lang},[lang])
 const setLang=(l:Lang)=>{setLangState(l);try{localStorage.setItem('sentinelops_lang',l)}catch{/* private mode */}}
 const toast=(msg:string,type:'ok'|'err'='ok')=>{const id=Date.now()+Math.random();setToasts(x=>[...x.slice(-3),{id,msg,type}]);setTimeout(()=>setToasts(x=>x.filter(y=>y.id!==id)),4500)}
 return <Ctx.Provider value={{lang,setLang,theme,toggleTheme:()=>setTheme(theme==='dark'?'light':'dark'),tr:(k)=>t(k,lang),toast,toasts}}>{children}<div aria-live="polite" className="fixed bottom-4 right-4 z-50 space-y-2">{toasts.map(x=><div key={x.id} role="status" className={`toast-in flex items-center gap-3 px-4 py-2.5 rounded-lg text-sm shadow-lg ${x.type==='err'?'bg-red-600 text-white':'bg-emerald-600 text-white'}`}><span>{x.type==='err'?'⚠':'✓'} {x.msg}</span><button aria-label="Dismiss notification" onClick={()=>setToasts(y=>y.filter(z=>z.id!==x.id))} className="opacity-80 hover:opacity-100">✕</button></div>)}</div></Ctx.Provider>}
export const useApp=()=>useContext(Ctx)
