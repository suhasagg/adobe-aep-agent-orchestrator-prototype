from aep_orchestrator.core.models import PlanStep, UserContext, Risk

class PolicyDenied(PermissionError): pass

ROLE_ACTIONS = {
    'analyst': {'insights.query','audience.read','journey.read','knowledge.search'},
    'marketer': {'insights.query','audience.read','audience.create','journey.read','journey.create','knowledge.search'},
    'admin': {'*'},
}

def authorize(user: UserContext, step: PlanStep) -> None:
    allowed=set()
    for role in user.roles:
        allowed |= ROLE_ACTIONS.get(role,set())
    key=f'{step.agent}.{step.action}'
    if '*' not in allowed and key not in allowed:
        raise PolicyDenied(f'{user.user_id} is not allowed to execute {key}')

def needs_approval(step: PlanStep, require_writes: bool=True) -> bool:
    return step.risk == Risk.HIGH or (require_writes and step.risk == Risk.WRITE)
