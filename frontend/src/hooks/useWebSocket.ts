import {useEffect,useRef,useState} from 'react'
import {wsUrl,getAccess} from '../services/api'
export interface WsEvent{type:string;payload:Record<string,unknown>;ts?:string}
export function useWebSocket(workspaceId:string,onEvent?:(e:WsEvent)=>void){
 const [connected,setConnected]=useState(false);const [lastEvent,setLastEvent]=useState<WsEvent|null>(null)
 const cbRef=useRef(onEvent);cbRef.current=onEvent
 useEffect(()=>{
  if(!workspaceId){setConnected(false);return}
  let closed=false;let ws:WebSocket|null=null;let timer:number|undefined;let attempt=0
  const connect=()=>{if(closed)return;try{ws=new WebSocket(wsUrl(workspaceId))}catch{return}
   ws.onopen=()=>{try{ws?.send(JSON.stringify({type:'auth',token:getAccess()??'',workspace_id:workspaceId}))}catch{/* close handles */} if(!closed){setConnected(true);attempt=0}}
   ws.onmessage=(ev)=>{try{const d=JSON.parse(ev.data) as WsEvent;setLastEvent(d);cbRef.current?.(d)}catch{/* ignore */}}
   ws.onclose=(ev)=>{setConnected(false)
    // 1008 = server rejected the token/membership; reconnecting with the
    // same token would loop forever. Polling fallback covers the gap.
    if(closed||ev.code===1008)return
    const delay=Math.min(30000,1000*2**Math.min(attempt,5))+Math.random()*500;attempt++
    timer=window.setTimeout(connect,delay)}
   ws.onerror=()=>{try{ws?.close()}catch{/* ignore */}}}
  connect()
  return ()=>{closed=true;window.clearTimeout(timer);try{ws?.close()}catch{/* ignore */}}
 },[workspaceId])
 return {connected,lastEvent}}
