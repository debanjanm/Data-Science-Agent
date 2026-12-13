"""In-memory dataset store for the API. One process, no persistence: datasets
are registered by upload or by built-in name and addressed by a short id.
"""

import uuid
from dataclasses import dataclass, field

import pandas as pd


@dataclass
class Dataset:
    """A registered dataset with its target and any trained models."""

    id: str
    name: str
    df: pd.DataFrame
    target: str | None = None
    models: dict = field(default_factory=dict)  # model name -> fitted pipeline
    best_model: str | None = None


class Store:
    """In-memory registry of datasets, keyed by short id."""

    def __init__(self) -> None:
        self._items: dict[str, Dataset] = {}

    def add(self, name: str, df: pd.DataFrame, target: str | None = None) -> Dataset:
        """Register a dataframe and return it with a fresh id."""
        item = Dataset(id=uuid.uuid4().hex[:8], name=name, df=df, target=target)
        self._items[item.id] = item
        return item

    def get(self, dataset_id: str) -> Dataset | None:
        """Look up a dataset by id (None if unknown)."""
        return self._items.get(dataset_id)

    def all(self) -> list[Dataset]:
        """Every registered dataset."""
        return list(self._items.values())
