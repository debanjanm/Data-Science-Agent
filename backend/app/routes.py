"""HTTP routes. Each handler is a thin wrapper over `etl/` or `ai/`."""

import io

import pandas as pd
from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel

from ai.agent_tools import run_agent
from ai.eda import rule_based_narrative, schema_overview
from ai.llm import get_chat_model
from ai.modeling import detect_task_type, predict, train_leaderboard
from backend.app.store import Dataset
from etl.cleaning import apply_plan, propose_plan
from etl.loaders import BUILT_IN_DATASETS, BUILT_IN_TARGETS, load_builtin

router = APIRouter()


class TrainRequest(BaseModel):
    """Body for training: optional target override."""

    target: str | None = None


class PredictRequest(BaseModel):
    """Body for prediction: rows to score and an optional model name."""

    model: str | None = None  # default: best model on the leaderboard
    rows: list[dict]


class AskRequest(BaseModel):
    """Body for the Copilot: a natural-language question."""

    question: str


def _get(request: Request, dataset_id: str) -> Dataset:
    item = request.app.state.store.get(dataset_id)
    if item is None:
        raise HTTPException(404, f"unknown dataset '{dataset_id}'")
    return item


def _summary(item: Dataset) -> dict:
    return {
        "id": item.id,
        "name": item.name,
        "rows": len(item.df),
        "columns": list(item.df.columns),
        "target": item.target,
    }


@router.get("/datasets/builtin")
def list_builtin() -> dict:
    """Names and descriptions of the built-in datasets."""
    return BUILT_IN_DATASETS


@router.post("/datasets/builtin/{name}")
def add_builtin(request: Request, name: str) -> dict:
    """Register a built-in dataset."""
    if name not in BUILT_IN_DATASETS:
        raise HTTPException(
            404, f"unknown built-in '{name}'; choose one of {list(BUILT_IN_DATASETS)}"
        )
    return _summary(request.app.state.store.add(name, load_builtin(name), BUILT_IN_TARGETS[name]))


@router.post("/datasets/upload")
async def upload(
    request: Request, file: UploadFile = File(...), target: str | None = Form(None)
) -> dict:
    """Register an uploaded CSV, optionally with its target column."""
    try:
        df = pd.read_csv(io.BytesIO(await file.read()))
    except Exception as exc:
        raise HTTPException(400, f"could not parse CSV: {exc}") from exc
    if target is not None and target not in df.columns:
        raise HTTPException(400, f"target '{target}' not in columns {list(df.columns)}")
    return _summary(request.app.state.store.add(file.filename or "upload", df, target))


@router.get("/datasets")
def list_datasets(request: Request) -> list[dict]:
    """All registered datasets."""
    return [_summary(item) for item in request.app.state.store.all()]


@router.get("/datasets/{dataset_id}/profile")
def profile(request: Request, dataset_id: str) -> dict:
    """Schema overview and rule-based notes for a dataset."""
    item = _get(request, dataset_id)
    return {
        "schema": schema_overview(item.df).to_dict("records"),
        "notes": rule_based_narrative(item.df),
    }


@router.post("/datasets/{dataset_id}/clean")
def clean(request: Request, dataset_id: str, dry_run: bool = False) -> dict:
    """Propose the rule-based cleaning plan and (unless `dry_run`) apply it in place."""
    item = _get(request, dataset_id)
    if item.target is None:
        raise HTTPException(400, "set a target first (upload with `target`)")
    plan = propose_plan(item.df, item.target)
    if not dry_run:
        item.df = apply_plan(item.df, plan)
    return {
        "plan": plan,
        "applied": not dry_run,
        "rows": len(item.df),
        "columns": list(item.df.columns),
    }


@router.post("/datasets/{dataset_id}/train")
def train(request: Request, dataset_id: str, body: TrainRequest) -> dict:
    """Train the model zoo and return the leaderboard."""
    item = _get(request, dataset_id)
    target = body.target or item.target
    if target is None or target not in item.df.columns:
        raise HTTPException(400, "provide a valid `target`")
    item.target = target
    task_type = detect_task_type(item.df, target)
    result = train_leaderboard(item.df, target, task_type)
    item.models = result["pipelines"]
    board = result["leaderboard"]
    item.best_model = board.iloc[0]["model"]
    return {
        "task_type": task_type,
        "primary_metric": result["primary_metric"],
        "leaderboard": board.to_dict("records"),
    }


@router.post("/datasets/{dataset_id}/predict")
def predict_rows(request: Request, dataset_id: str, body: PredictRequest) -> list[dict]:
    """Score rows with a trained model (default: the best one)."""
    item = _get(request, dataset_id)
    if not item.models:
        raise HTTPException(409, "train a model first")
    name = body.model or item.best_model
    if name not in item.models:
        raise HTTPException(404, f"unknown model '{name}'; trained: {list(item.models)}")
    task_type = detect_task_type(item.df, item.target)
    return predict(item.models[name], pd.DataFrame(body.rows), task_type).to_dict("records")


@router.post("/datasets/{dataset_id}/ask")
def ask(request: Request, dataset_id: str, body: AskRequest) -> dict:
    """Run the Copilot agent on a question about the dataset."""
    item = _get(request, dataset_id)
    model = get_chat_model()
    if model is None:
        raise HTTPException(503, "Copilot needs OPENROUTER_API_KEY")
    return run_agent(item.df, item.name, model, body.question)
