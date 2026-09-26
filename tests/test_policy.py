import pytest
from aep_orchestrator.security.policy import authorize,PolicyDenied,needs_approval
from aep_orchestrator.core.models import *
def test_analyst_read_allowed(): authorize(UserContext(user_id='u',roles={'analyst'}),PlanStep(id='1',agent='audience',action='read'))
def test_analyst_write_denied():
    with pytest.raises(PolicyDenied): authorize(UserContext(user_id='u',roles={'analyst'}),PlanStep(id='1',agent='audience',action='create',risk=Risk.WRITE))
def test_write_needs_approval(): assert needs_approval(PlanStep(id='1',agent='audience',action='create',risk=Risk.WRITE))
