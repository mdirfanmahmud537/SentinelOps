import {useQuery} from '@tanstack/react-query'
import {Card,EmptyState,ErrorState,Skeleton,PageHeader} from '../components/ui'
import {API_ORIGIN} from '../services/api'
export default function Health(){const q=useQuery({queryKey:['health'],queryFn:async()=>{const r=await fetch(`${API_ORIGIN}/health`);if(!r.ok)throw new Error(`Health check failed: ${r.status}`);return r.json() as Promise<{status:string;db:string;version:string}>}})
 if(q.isLoading)return <Skeleton className="h-40"/>
 if(q.isError)return <ErrorState message={(q.error as Error).message} onRetry={()=>q.refetch()}/>
 return <div><PageHeader title="System Health" sub="Backend health endpoint"/><Card><p>Status: <b>{q.data?.status}</b></p><p>Database: <b>{q.data?.db}</b></p><p>Version: <span className="font-mono">{q.data?.version}</span></p></Card>{!q.data&&<EmptyState title="No data yet" desc="Health endpoint returned no data."/>}</div>}
