from .models import MemoryKind, MemoryRecord

class MemoryManager:
    """Policy-aware facade. Production adapters can map semantic/procedural records to pgvector/LangGraph Store."""
    def __init__(self, store): self.store=store
    def ns(self, ctx, kind): return (ctx['tenant_id'],ctx['sandbox'],ctx['principal_id'],kind.value)
    async def remember(self, ctx, kind:MemoryKind, text:str, **meta):
        if not text.strip(): return None
        rec=MemoryRecord(ctx['tenant_id'],ctx['sandbox'],ctx['principal_id'],kind,text,metadata=meta)
        return await self.store.put(self.ns(ctx,kind), rec)
    async def recall(self, ctx, query:str, kinds=(MemoryKind.SEMANTIC,MemoryKind.EPISODIC,MemoryKind.PROCEDURAL), limit=8):
        out=[]
        for kind in kinds: out += await self.store.search(self.ns(ctx,kind), query, limit=limit)
        return sorted(out,key=lambda x:getattr(x,'importance',.5)*getattr(x,'confidence',.8),reverse=True)[:limit]
