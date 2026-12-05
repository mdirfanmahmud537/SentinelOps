import {useEffect,useRef,useState,useCallback} from 'react'
import {wsUrl} from '../services/api'
export interface WsEvent{type:string;payload:Record<string,unknown>;ts?:string}
export function useWebSocket(workspaceId:string,onEvent?:(e:WsEvent)=>void){
 const [connected,setConnected]=useState(false);const [lastEvent,setLastEvent]=useState<WsEvent|null>(null);const wsRef=useRef<WebSocket|null>(null);const timer=useRef<number|undefined>(undefined);const attempt=useRef(0)
 const connect=useCallback(()=>{if(!workspaceId)return;try{const ws=new WebSocket(wsUrl(workspaceId));wsRef.current=ws
  ws.onopen=()=>{setConnected(true);attempt.current=0}
  ws.onmessage=(ev)=>{try{const d=JSON.parse(ev.data) as WsEvent;setLastEvent(d);onEvent?.(d)}catch{/* ignore */}}
  ws.onclose=()=>{setConnected(false);const delay=Math.min(30000,1000*2**attempt.current);attempt.current++;timer.current=window.setTimeout(connect,delay)}
  ws.onerror=()=>{try{ws.close()}catch{/* ignore */}}}catch{/* offline: polling fallback */}},[workspaceId])
 useEffect(()=>{connect();return ()=>{window.clearTimeout(timer.current);try{wsRef.current?.close()}catch{/* ignore */}}},[connect])
 return {connected,lastEvent}}
