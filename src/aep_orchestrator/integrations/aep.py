import httpx
from tenacity import retry, stop_after_attempt, wait_exponential
from aep_orchestrator.core.config import settings

class AEPClient:
    def __init__(self):
        self.base=settings.aep_base_url.rstrip('/')
    def headers(self, sandbox: str):
        return {
            'Authorization': f'Bearer {settings.aep_access_token}',
            'x-api-key': settings.aep_api_key,
            'x-gw-ims-org-id': settings.aep_org_id,
            'x-sandbox-name': sandbox,
            'Content-Type':'application/json',
        }
    @retry(stop=stop_after_attempt(3), wait=wait_exponential(min=1,max=8))
    async def request(self, method: str, path: str, sandbox: str, **kwargs):
        if not settings.aep_access_token:
            return {'mock': True, 'method':method, 'path':path, 'payload':kwargs.get('json')}
        async with httpx.AsyncClient(timeout=settings.request_timeout_seconds) as c:
            r=await c.request(method, self.base+path, headers=self.headers(sandbox), **kwargs)
            r.raise_for_status()
            return r.json() if r.content else {'ok':True}
