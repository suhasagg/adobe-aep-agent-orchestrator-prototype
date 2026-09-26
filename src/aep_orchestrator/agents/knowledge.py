from .base import FunctionalAgent
from aep_orchestrator.knowledge.service import KnowledgeService
from aep_orchestrator.core.models import AgentResult
class KnowledgeAgent(FunctionalAgent):
    name='knowledge'
    def __init__(self): self.k=KnowledgeService()
    async def execute(self, step, user):
        data=await self.k.search(step.args.get('query',''),user.tenant_id)
        return AgentResult(step_id=step.id,ok=True,data=data)
