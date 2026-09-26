import json
from langchain_core.messages import SystemMessage

def nodes(llm, memory, registry, policy):
    async def retrieve_memory(s):
        ctx={k:s[k] for k in ('tenant_id','sandbox','principal_id')}
        q=str(s['messages'][-1].content); rows=await memory.recall(ctx,q)
        return {'memory_context':[r.text for r in rows]}
    async def plan(s):
        prompt='Return JSON with intent, agents, steps, risk. Never grant permissions. User request: '+str(s['messages'][-1].content)
        r=await llm.ainvoke([SystemMessage(content=prompt)])
        try: d=json.loads(r.content)
        except Exception: d={'intent':'general','agents':['knowledge'],'steps':[{'agent':'knowledge'}],'risk':'low'}
        return {'intent':d.get('intent','general'),'selected_agents':d.get('agents',['knowledge']),'plan':d.get('steps',[]),'risk':d.get('risk','low')}
    async def authorize(s):
        decision=policy.evaluate(s)
        return {'approval_required':decision['approval_required']}
    async def execute(s):
        results={}
        for name in s.get('selected_agents',[]): results[name]=await registry.get(name).run(s)
        return {'agent_results':results}
    async def synthesize(s):
        r=await llm.ainvoke('Synthesize grounded answer from: '+json.dumps(s.get('agent_results',{}),default=str))
        return {'final_answer':r.content}
    return retrieve_memory,plan,authorize,execute,synthesize
