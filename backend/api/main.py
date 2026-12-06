from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from backend.core.mission import run_blackout
from backend.core.persistence import ReportStore

app = FastAPI(title="BlackMeridian", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_methods=["GET", "POST"], allow_headers=["*"])


class RunRequest(BaseModel):
    seed: int = 0


@app.get("/api/health")
def api_health():
    return {"status": "ok"}


@app.post("/api/missions", status_code=201)
def create_mission(request: RunRequest):
    report = run_blackout(request.seed)
    ReportStore().save(report)
    return report


@app.get("/api/missions")
def list_missions():
    return ReportStore().list()


@app.get("/api/missions/{mission_id}")
def get_mission(mission_id: str):
    report = ReportStore().get(mission_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Mission not found")
    return report
