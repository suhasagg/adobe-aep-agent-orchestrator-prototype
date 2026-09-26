import pytest
from aep_orchestrator.memory.manager import MemoryManager
from aep_orchestrator.memory.store import InMemoryStore
from aep_orchestrator.memory.models import MemoryKind
@pytest.mark.asyncio
async def test_tenant_isolation():
 m=MemoryManager(InMemoryStore()); a={'tenant_id':'a','sandbox':'prod','principal_id':'u'}; b={'tenant_id':'b','sandbox':'prod','principal_id':'u'}
 await m.remember(a,MemoryKind.SEMANTIC,'VIP audience prefers email')
 assert len(await m.recall(a,'VIP email'))==1 and len(await m.recall(b,'VIP email'))==0
