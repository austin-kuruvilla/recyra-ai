from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from .analyst import analyze
from .engine import SimulationError, engine
from .models import AnalystRequest, AnalystResponse, MitigationRequest, SimulationRequest


app = FastAPI(
    title="ReCyra AI API",
    description="ReCyra AI: see the risk before you make the change.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/environment")
def get_environment():
    return engine.public_environment()


@app.post("/api/simulate")
def simulate(request: SimulationRequest):
    try:
        return engine.simulate(
            [change.model_dump() for change in request.changes], request.duration_hours
        )
    except SimulationError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/compare")
def compare(request: MitigationRequest):
    try:
        return engine.compare_mitigations(
            [change.model_dump() for change in request.changes],
            request.budget,
            request.duration_hours,
        )
    except SimulationError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/analyst/message", response_model=AnalystResponse)
def analyst_message(request: AnalystRequest):
    return analyze(request.message, session_id=request.session_id)
