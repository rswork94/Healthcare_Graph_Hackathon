"""Checkpoint storage for the LangGraph graphs.

A checkpoint file is read back into Python objects. The serializer is given an
explicit list of the types it may rebuild (the contract models and enums of
``hcgraph.schemas``), so nothing else found in a checkpoint file becomes an object.
"""

from __future__ import annotations

import enum
import importlib
import inspect
import pkgutil
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path

import aiosqlite
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver
from pydantic import BaseModel

import hcgraph.schemas


@lru_cache(maxsize=1)
def checkpoint_types() -> tuple[tuple[str, str], ...]:
    """``(module, class name)`` of every contract model and enum defined in ``hcgraph.schemas``."""
    found: set[tuple[str, str]] = set()
    for info in pkgutil.iter_modules(hcgraph.schemas.__path__, prefix="hcgraph.schemas."):
        module = importlib.import_module(info.name)
        for name, value in vars(module).items():
            if (
                inspect.isclass(value)
                and value.__module__ == module.__name__
                and issubclass(value, BaseModel | enum.Enum)
            ):
                found.add((module.__name__, name))
    return tuple(sorted(found))


def checkpoint_serializer() -> JsonPlusSerializer:
    return JsonPlusSerializer(allowed_msgpack_modules=checkpoint_types())


@asynccontextmanager
async def sqlite_checkpointer(path: Path) -> AsyncIterator[AsyncSqliteSaver]:
    """A SQLite checkpointer at ``path`` that rebuilds only the contract types."""
    path.parent.mkdir(parents=True, exist_ok=True)
    async with aiosqlite.connect(str(path)) as connection:
        yield AsyncSqliteSaver(connection, serde=checkpoint_serializer())


async def other_threads(saver: AsyncSqliteSaver, keep: list[str]) -> list[str]:
    """Thread IDs in the checkpoint file other than ``keep``."""
    await saver.setup()
    async with saver.conn.execute("SELECT DISTINCT thread_id FROM checkpoints") as cursor:
        found = [str(row[0]) async for row in cursor]
    return sorted(set(found) - set(keep))


async def drop_threads(saver: AsyncSqliteSaver, thread_ids: list[str]) -> None:
    """Delete threads and give the freed pages back to the file system."""
    if not thread_ids:
        return
    for thread_id in thread_ids:
        await saver.adelete_thread(thread_id)
    await saver.conn.commit()
    await saver.conn.execute("VACUUM")


__all__ = [
    "checkpoint_serializer",
    "checkpoint_types",
    "drop_threads",
    "other_threads",
    "sqlite_checkpointer",
]
