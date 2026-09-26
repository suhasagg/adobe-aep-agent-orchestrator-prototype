from .base import FunctionalAgent
from aep_orchestrator.integrations.aep import AEPClient
from aep_orchestrator.core.models import AgentResult
class InsightsAgent(FunctionalAgent):
    name='insights'
    def __init__(self): self.aep=AEPClient()
    async def execute(self, step, user):
        if step.action!='query': return AgentResult(step_id=step.id,ok=False,error='unsupported insights action')
        data=await self.aep.request('POST','/data/foundation/query/queries',user.sandbox,json={'sql':step.args.get('sql','SELECT 1')})
        return AgentResult(step_id=step.id,ok=True,data=data)
