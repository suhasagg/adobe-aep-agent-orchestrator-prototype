class KnowledgeService:
    """Small interface standing in for enterprise hybrid/vector retrieval."""
    async def search(self, query: str, tenant_id: str, k: int=5):
        docs=[
            {'id':'policy-1','text':'Writes to customer-experience resources require authorization and may require human approval.'},
            {'id':'ops-1','text':'Use sandbox isolation and least privilege for Experience Platform operations.'},
        ]
        return [d for d in docs if any(w.lower() in d['text'].lower() for w in query.split())][:k] or docs[:k]
