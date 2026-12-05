import {useQuery,useMutation,useQueryClient} from '@tanstack/react-query'
import {get,post,patch,del} from '../services/api'
import {useAuth} from '../context/AuthContext'
import type {Paginated,Service,Check,Incident,AlertRule,NotificationItem,Insight,DashboardData,Agent,AuditLog,Member,StatusPage,ApiKey,RecoveryAction} from '../types'
export function useWid(){const {workspace}=useAuth();return workspace?.id||''}
export function useDashboard(){const wid=useWid();return useQuery({queryKey:['dashboard',wid],queryFn:()=>get<DashboardData>(`/workspaces/${wid}/dashboard`),enabled:!!wid})}
export function useTimeseries(metric='response_time',range='24h'){const wid=useWid();return useQuery({queryKey:['timeseries',wid,metric,range],queryFn:()=>get<{points:{t:string;value:number}[]}>(`/workspaces/${wid}/dashboard/timeseries?metric=${metric}&range=${range}`),enabled:!!wid})}
export function useServices(type?:string,search=''){const wid=useWid();return useQuery({queryKey:['services',wid,type,search],queryFn:()=>get<Paginated<Service>>(`/workspaces/${wid}/services?${type?`type=${type}&`:''}${search?`search=${encodeURIComponent(search)}&`:''}page=1&page_size=50`),enabled:!!wid})}
export function useService(id?:string){const wid=useWid();return useQuery({queryKey:['service',wid,id],queryFn:()=>get<Service>(`/workspaces/${wid}/services/${id}`),enabled:!!wid&&!!id})}
export function useChecks(id?:string){const wid=useWid();return useQuery({queryKey:['checks',wid,id],queryFn:()=>get<Paginated<Check>>(`/workspaces/${wid}/services/${id}/checks?page=1&page_size=50`),enabled:!!wid&&!!id})}
export function useMetrics(id?:string,range='24h'){const wid=useWid();return useQuery({queryKey:['metrics',wid,id,range],queryFn:()=>get<{points:{t:string;response_time_ms:number;up:number}[];uptime_pct:number;avg_ms:number;p95_ms:number;checks_total:number;checks_failed:number}>(`/workspaces/${wid}/services/${id}/metrics?range=${range}`),enabled:!!wid&&!!id})}
export function useIncidents(status=''){const wid=useWid();return useQuery({queryKey:['incidents',wid,status],queryFn:()=>get<Paginated<Incident>>(`/workspaces/${wid}/incidents?${status?`status=${status}&`:''}page=1&page_size=50`),enabled:!!wid})}
export function useIncident(id?:string){const wid=useWid();return useQuery({queryKey:['incident',wid,id],queryFn:()=>get<Incident&{timeline:unknown[];comments:{id:string;body:string;created_at:string;author?:string}[]}>(`/workspaces/${wid}/incidents/${id}`),enabled:!!wid&&!!id})}
export function useAlertRules(){const wid=useWid();return useQuery({queryKey:['alert-rules',wid],queryFn:()=>get<Paginated<AlertRule>|AlertRule[]>(`/workspaces/${wid}/alert-rules`),enabled:!!wid})}
export function useNotifications(){const wid=useWid();return useQuery({queryKey:['notifications',wid],queryFn:()=>get<Paginated<NotificationItem>>(`/workspaces/${wid}/notifications?page=1&page_size=20`),enabled:!!wid,refetchInterval:60000})}
export function useInsights(){const wid=useWid();return useQuery({queryKey:['insights',wid],queryFn:()=>get<Paginated<Insight>>(`/workspaces/${wid}/insights?page=1&page_size=50`),enabled:!!wid})}
export function useAgents(){const wid=useWid();return useQuery({queryKey:['agents',wid],queryFn:()=>get<Paginated<Agent>|Agent[]>(`/workspaces/${wid}/agents`),enabled:!!wid})}
export function useServers(){const wid=useWid();return useQuery({queryKey:['servers',wid],queryFn:()=>get<unknown[]>(`/workspaces/${wid}/servers`),enabled:!!wid})}
export function useMembers(){const wid=useWid();return useQuery({queryKey:['members',wid],queryFn:()=>get<Member[]>(`/workspaces/${wid}/members`),enabled:!!wid})}
export function useAudit(){const wid=useWid();return useQuery({queryKey:['audit',wid],queryFn:()=>get<Paginated<AuditLog>>(`/workspaces/${wid}/audit-logs?page=1&page_size=50`),enabled:!!wid})}
export function useStatusPages(){const wid=useWid();return useQuery({queryKey:['status-pages',wid],queryFn:()=>get<StatusPage[]>(`/workspaces/${wid}/status-pages`),enabled:!!wid})}
export function useApiKeys(){const wid=useWid();return useQuery({queryKey:['api-keys',wid],queryFn:()=>get<ApiKey[]>(`/workspaces/${wid}/api-keys`),enabled:!!wid})}
export function useSettings(){const wid=useWid();return useQuery({queryKey:['settings',wid],queryFn:()=>get<Record<string,unknown>>(`/workspaces/${wid}/settings`),enabled:!!wid})}
export function useRecovery(){const wid=useWid();return useQuery({queryKey:['recovery',wid],queryFn:()=>get<RecoveryAction[]>(`/workspaces/${wid}/recovery-actions`),enabled:!!wid})}
export function useAnalyticsOverview(){const wid=useWid();return useQuery({queryKey:['analytics',wid],queryFn:()=>get<Record<string,unknown>>(`/workspaces/${wid}/analytics/overview`),enabled:!!wid})}
export function useInvalidate(){const qc=useQueryClient();return ()=>qc.invalidateQueries()}
export function useCreateService(){const wid=useWid();const qc=useQueryClient();return useMutation({mutationFn:(b:Partial<Service>)=>post<Service>(`/workspaces/${wid}/services`,b),onSuccess:()=>qc.invalidateQueries({queryKey:['services',wid]})})}
export function useIncidentAction(id:string){const wid=useWid();const qc=useQueryClient();return useMutation({mutationFn:({action,body}:{action:string;body?:unknown})=>post(`/workspaces/${wid}/incidents/${id}/${action}`,body||{}),onSuccess:()=>{qc.invalidateQueries({queryKey:['incident',wid,id]});qc.invalidateQueries({queryKey:['incidents',wid]})}})}
export function useDeleteService(){const wid=useWid();const qc=useQueryClient();return useMutation({mutationFn:(id:string)=>del(`/workspaces/${wid}/services/${id}`),onSuccess:()=>qc.invalidateQueries({queryKey:['services',wid]})})}
