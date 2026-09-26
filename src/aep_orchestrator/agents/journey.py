from .base import FunctionalAgent
from aep_orchestrator.integrations.aep import AEPClient
from aep_orchestrator.core.models import AgentResult
class JourneyAgent(FunctionalAgent):
    name='journey'
    def __init__(self): self.aep=AEPClient()
    async def execute(self, step, user):
        # Endpoint is intentionally adapter-configurable in a real deployment.
        path='/journey-orchestration/journeys'
        method='GET' if step.action=='read' else 'POST' if step.action=='create' else None
        if not method: return AgentResult(step_id=step.id,ok=False,error='unsupported journey action')
        data=await self.aep.request(method,path,user.sandbox,json=step.args if method=='POST' else None)
        return AgentResult(step_id=step.id,ok=True,data=data)
