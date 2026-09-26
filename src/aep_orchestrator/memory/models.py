from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import StrEnum
from typing import Any

class MemoryKind(StrEnum):
    WORKING='working'; EPISODIC='episodic'; SEMANTIC='semantic'; PROCEDURAL='procedural'; SUMMARY='summary'

@dataclass(frozen=True)
class MemoryRecord:
    tenant_id:str; sandbox:str; principal_id:str; kind:MemoryKind; text:str
    importance:float=.5; confidence:float=.8; metadata:dict[str,Any]=field(default_factory=dict)
    created_at:datetime=field(default_factory=lambda:datetime.now(timezone.utc))
