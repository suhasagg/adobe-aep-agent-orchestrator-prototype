from collections import defaultdict
class InMemoryStore:
    def __init__(self): self.data=defaultdict(list)
    async def put(self, namespace, record): self.data[namespace].append(record); return record
    async def search(self, namespace, query, limit=8):
        q=set(query.lower().split()); rows=self.data.get(namespace,[])
        return sorted(rows,key=lambda r:len(q & set(r.text.lower().split())),reverse=True)[:limit]
