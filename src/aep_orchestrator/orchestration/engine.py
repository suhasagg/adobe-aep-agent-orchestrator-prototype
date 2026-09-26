import asyncio, uuid
from aep_orchestrator.agents.registry import AGENTS
from aep_orchestrator.core.models import *
from aep_orchestrator.core.config import settings
from aep_orchestrator.security.policy import authorize, needs_approval
from aep_orchestrator.storage.repository import save_run,audit,get_approval

class Orchestrator:
    async def execute(self, plan: Plan, user: UserContext, run_id: str|None=None):
        run_id=run_id or str(uuid.uuid4()); results=[]; completed=set()
        await audit(run_id,'plan.created',plan.model_dump())
        while len(completed)<len(plan.steps):
            ready=[s for s in plan.steps if s.id not in completed and all(d in completed for d in s.depends_on)]
            if not ready: raise RuntimeError('dependency cycle or blocked plan')
            progressed=False
            for step in ready[:settings.max_parallel_steps]:
                authorize(user,step)
                if needs_approval(step,settings.require_approval_for_writes):
                    approval=await get_approval(run_id,step.id)
                    if approval is None:
                        step.status=StepStatus.WAITING_APPROVAL
                        await save_run(run_id,'waiting_approval',{'plan':plan.model_dump(),'results':[r.model_dump() for r in results]})
                        await audit(run_id,'approval.required',{'step':step.model_dump()})
                        return OrchestrationResponse(run_id=run_id,status='waiting_approval',plan=plan,results=results,summary=f'Approval required for {step.id}')
                    if not approval:
                        step.status=StepStatus.SKIPPED; completed.add(step.id); progressed=True; continue
                step.status=StepStatus.RUNNING; await audit(run_id,'step.started',step.model_dump())
                try:
                    agent=AGENTS[step.agent]; result=await agent.execute(step,user)
                    step.status=StepStatus.SUCCEEDED if result.ok else StepStatus.FAILED
                except Exception as e:
                    result=AgentResult(step_id=step.id,ok=False,error=f'{type(e).__name__}: {e}'); step.status=StepStatus.FAILED
                results.append(result); completed.add(step.id); progressed=True
                await audit(run_id,'step.finished',result.model_dump())
                if not result.ok:
                    await save_run(run_id,'failed',{'plan':plan.model_dump(),'results':[r.model_dump() for r in results]})
                    return OrchestrationResponse(run_id=run_id,status='failed',plan=plan,results=results,summary='Execution failed')
            if not progressed: break
        await save_run(run_id,'succeeded',{'plan':plan.model_dump(),'results':[r.model_dump() for r in results]})
        return OrchestrationResponse(run_id=run_id,status='succeeded',plan=plan,results=results,summary='Plan completed successfully')
