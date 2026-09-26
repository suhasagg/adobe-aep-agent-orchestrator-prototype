import pytest
from aep_orchestrator.orchestration.planner import Planner
@pytest.mark.asyncio
async def test_audience_create():
    p=await Planner().plan('Create an audience for high intent customers')
    assert p.steps[0].agent=='audience' and p.steps[0].action=='create'
