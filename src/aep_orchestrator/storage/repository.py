import json, time
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from sqlalchemy import text
from aep_orchestrator.core.config import settings

engine=create_async_engine(settings.database_url)
Session=async_sessionmaker(engine,expire_on_commit=False)

async def init_db():
    async with engine.begin() as c:
        await c.execute(text('CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY, status TEXT, payload TEXT, created REAL, updated REAL)'))
        await c.execute(text('CREATE TABLE IF NOT EXISTS approvals (run_id TEXT, step_id TEXT, approved INTEGER, actor TEXT, created REAL, PRIMARY KEY(run_id,step_id))'))
        await c.execute(text('CREATE TABLE IF NOT EXISTS audit (id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT, event TEXT, payload TEXT, created REAL)'))

async def save_run(run_id,status,payload):
    now=time.time(); body=json.dumps(payload,default=str)
    async with Session() as s:
        await s.execute(text('INSERT INTO runs(id,status,payload,created,updated) VALUES(:i,:s,:p,:n,:n) ON CONFLICT(id) DO UPDATE SET status=:s,payload=:p,updated=:n'),{'i':run_id,'s':status,'p':body,'n':now}); await s.commit()
async def audit(run_id,event,payload):
    async with Session() as s:
        await s.execute(text('INSERT INTO audit(run_id,event,payload,created) VALUES(:r,:e,:p,:c)'),{'r':run_id,'e':event,'p':json.dumps(payload,default=str),'c':time.time()}); await s.commit()
async def set_approval(run_id,step_id,approved,actor):
    async with Session() as s:
        await s.execute(text('INSERT INTO approvals(run_id,step_id,approved,actor,created) VALUES(:r,:s,:a,:u,:c) ON CONFLICT(run_id,step_id) DO UPDATE SET approved=:a,actor=:u,created=:c'),{'r':run_id,'s':step_id,'a':1 if approved else 0,'u':actor,'c':time.time()}); await s.commit()
async def get_approval(run_id,step_id):
    async with Session() as s:
        row=(await s.execute(text('SELECT approved FROM approvals WHERE run_id=:r AND step_id=:s'),{'r':run_id,'s':step_id})).first()
        return None if row is None else bool(row[0])
