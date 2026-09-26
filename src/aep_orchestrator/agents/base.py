from abc import ABC, abstractmethod
from aep_orchestrator.core.models import PlanStep, UserContext, AgentResult

class FunctionalAgent(ABC):
    name: str
    @abstractmethod
    async def execute(self, step: PlanStep, user: UserContext) -> AgentResult: ...
