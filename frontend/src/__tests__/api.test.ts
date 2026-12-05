import {describe,it,expect,vi,beforeEach} from 'vitest'
import {setTokens,clearTokens,refreshAccess,apiFetch} from '../services/api'
beforeEach(()=>{localStorage.clear();vi.restoreAllMocks()})
describe('token refresh',()=>{
 it('refreshAccess returns null without a refresh token',async()=>{expect(await refreshAccess()).toBeNull()})
 it('apiFetch retries once after 401 when refresh succeeds',async()=>{
  setTokens('old','good-refresh')
  const fetchMock=vi.fn()
   .mockResolvedValueOnce(new Response(JSON.stringify({detail:'unauth'}),{status:401}))
   .mockResolvedValueOnce(new Response(JSON.stringify({access_token:'new',refresh_token:'new-r'}),{status:200}))
   .mockResolvedValueOnce(new Response(JSON.stringify({ok:true}),{status:200}))
  vi.stubGlobal('fetch',fetchMock)
  const res=await apiFetch('/workspaces/x/dashboard')
  expect(res.status).toBe(200);expect(localStorage.getItem('sentinelops_access')).toBe('new')
 })
 it('clearTokens removes tokens',()=>{setTokens('a','b');clearTokens();expect(localStorage.getItem('sentinelops_access')).toBeNull()})
})
