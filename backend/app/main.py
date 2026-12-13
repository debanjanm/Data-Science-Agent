"""FastAPI service over the `ai/` package: the same data, AutoML and Copilot
capabilities as the Streamlit UI, exposed over HTTP.

    scripts/backend.sh        # http://localhost:8000/docs
"""

from fastapi import FastAPI

from backend.app.routes import router
from backend.app.store import Store

app = FastAPI(title="Agentic Data Science API", version="0.1.0")
app.state.store = Store()
app.include_router(router)


@app.get("/health")
def health() -> dict:
    """Liveness check."""
    return {"status": "ok"}
