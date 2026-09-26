from .base import FunctionalAgent
from aep_orchestrator.integrations.aep import AEPClient
from aep_orchestrator.core.models import *
class AudienceAgent(FunctionalAgent):
    name='audience'
    def __init__(self): self.aep=AEPClient()
    async def execute(self, step, user):
        if step.action=='read': data=await self.aep.request('GET','/data/core/ups/segments',user.sandbox)
        elif step.action=='create': data=await self.aep.request('POST','/data/core/ups/segments',user.sandbox,json=step.args)
        else: return AgentResult(step_id=step.id,ok=False,error='unsupported audience action')
        return AgentResult(step_id=step.id,ok=True,data=data)
