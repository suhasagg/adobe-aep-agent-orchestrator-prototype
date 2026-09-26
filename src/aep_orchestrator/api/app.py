from fastapi import FastAPI, HTTPException
from aep_orchestrator.core.models import AgentRequest, Plan
from aep_orchestrator.orchestration.planner import Planner
from aep_orchestrator.orchestration.engine import Orchestrator
from aep_orchestrator.storage.repository import init_db,set_approval

app=FastAPI(title='AEP-style Agent Orchestrator Reference',version='0.1.0')
planner=Planner(); engine=Orchestrator()
@app.on_event('startup')
async def startup(): await init_db()
@app.get('/health')
async def health(): return {'status':'ok'}
@app.post('/v1/orchestrate')
async def orchestrate(req: AgentRequest):
    try:
        plan=await planner.plan(req.prompt)
        return await engine.execute(plan,req.user)
    except PermissionError as e: raise HTTPException(403,str(e))
    except ValueError as e: raise HTTPException(400,str(e))
@app.post('/v1/runs/{run_id}/approvals/{step_id}')
async def approve(run_id:str,step_id:str,approved:bool,actor:str):
    await set_approval(run_id,step_id,approved,actor); return {'ok':True}
@app.post('/v1/runs/{run_id}/resume')
async def resume(run_id:str, plan:Plan, req:AgentRequest):
    return await engine.execute(plan,req.user,run_id)
