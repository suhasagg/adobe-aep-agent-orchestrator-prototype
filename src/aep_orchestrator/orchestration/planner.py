import re, uuid
from aep_orchestrator.core.models import Plan, PlanStep, Risk
from aep_orchestrator.core.config import settings

class Planner:
    """Deterministic fallback planner. Replace/augment with an approved LLM provider in production."""
    async def plan(self, prompt: str) -> Plan:
        p=prompt.lower(); steps=[]
        def add(agent, action, args=None, risk=Risk.READ, deps=None):
            steps.append(PlanStep(id=f's{len(steps)+1}',agent=agent,action=action,args=args or {},risk=risk,depends_on=deps or []))
        if any(x in p for x in ['policy','documentation','how do','what is']): add('knowledge','search',{'query':prompt})
        if 'audience' in p:
            if any(x in p for x in ['create','build','make']): add('audience','create',{'name':f'agent-{uuid.uuid4().hex[:8]}','description':prompt},Risk.WRITE)
            else: add('audience','read')
        if 'journey' in p:
            if any(x in p for x in ['create','launch','build']): add('journey','create',{'name':f'journey-{uuid.uuid4().hex[:8]}','objective':prompt},Risk.WRITE)
            else: add('journey','read')
        if any(x in p for x in ['insight','sql','performance','analyze','analyse']):
            sql='SELECT 1 AS health_check'
            m=re.search(r'```sql\s*(.*?)```',prompt,re.I|re.S)
            if m: sql=m.group(1).strip()
            add('insights','query',{'sql':sql})
        if not steps: add('knowledge','search',{'query':prompt})
        if len(steps)>settings.max_plan_steps: raise ValueError('plan exceeds max steps')
        return Plan(objective=prompt,steps=steps)
