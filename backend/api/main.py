from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from backend.core.models import ScenarioConfig
from backend.core.ownership import single_runtime
from backend.core.persistence import ReportStore
from backend.core.runtime import MissionRuntime


@asynccontextmanager
async def lifespan(app: FastAPI):
    store = ReportStore()
    with single_runtime(str(store.engine.url)):
        runtime = MissionRuntime(store)
        app.state.runtime = runtime
        runtime.resume()
        try:
            yield
        finally:
            runtime.stop()


app = FastAPI(title="BlackMeridian", version="0.1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_methods=["GET", "POST"], allow_headers=["*"])


class RunRequest(BaseModel):
    seed: int = 0
    scenario: ScenarioConfig = ScenarioConfig()


@app.get("/api/health")
def api_health():
    return {"status": "ok"}


@app.post("/api/missions", status_code=202)
def create_mission(request: RunRequest, http: Request):
    runtime: MissionRuntime = http.app.state.runtime
    report = runtime.create(request.seed, request.scenario)
    runtime.start(report.id)
    return report


@app.get("/api/missions")
def list_missions(http: Request):
    store = http.app.state.runtime.store
    return sorted(store.all_jobs() + store.list(), key=lambda r: r.created_at, reverse=True)


@app.get("/api/missions/{mission_id}")
def get_mission(mission_id: str, http: Request):
    store = http.app.state.runtime.store
    job = store.job(mission_id)
    report = job[0] if job else store.get(mission_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Mission not found")
    return report


@app.post("/api/missions/{mission_id}/cancel")
def cancel_mission(mission_id: str, http: Request):
    runtime = http.app.state.runtime
    report = runtime.cancel(mission_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Active mission not found")
    return report


@app.get("/api/missions/{mission_id}/audit")
def mission_audit(mission_id: str, http: Request):
    store = http.app.state.runtime.store
    if store.job(mission_id) is None:
        raise HTTPException(status_code=404, detail="Mission audit not found")
    return store.audit_entries(mission_id)
