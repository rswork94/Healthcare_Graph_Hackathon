"""The model that answers, the provider, and its key: set from the console's sidebar.

``GET /llm`` tells any caller which model and provider answer now, where each provider's key
comes from (``console``, ``env`` or none), and what a typical answer costs on each selectable
model. ``PUT /llm`` (``config:write``) switches the model or the provider and sets or clears a key
for a provider. A key typed here is kept in the server's memory only: it is never returned,
logged, audited or written to disk, so it is gone after a restart; ``HCGRAPH_OPENROUTER_API_KEY``
or ``HCGRAPH_ANTHROPIC_API_KEY`` in ``.env`` keeps one across restarts.
"""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import Field, SecretStr

from hcgraph.api.deps import State, require
from hcgraph.schemas import Record
from hcgraph.security import Principal, Scope

router = APIRouter(tags=["llm"])

ProviderId = Literal["openrouter", "anthropic"]
KeySource = Literal["console", "env"]


class ModelChoice(Record):
    id: str
    label: str
    note: str
    usd_per_mtok_input: float
    usd_per_mtok_output: float
    #: About 4,000 prompt tokens and 600 answer tokens; a cache hit costs nothing.
    usd_per_question: float


class ProviderChoice(Record):
    id: ProviderId
    label: str
    #: Where this provider's key comes from, if it has one. The key itself is never returned.
    key_source: KeySource | None = None


class LlmStatus(Record):
    #: ``live`` when questions reach Claude; ``mock`` otherwise (no key, or mock mode without one).
    mode: Literal["live", "mock"]
    #: The chosen provider, live or not.
    provider: ProviderId
    key_source: KeySource | None = None
    providers: list[ProviderChoice]
    model: str
    fallback_model: str
    mock_mode: bool
    #: The last live call's error type and HTTP status (never its message), or ``None``.
    last_error: str | None = None
    last_ok_at: float | None = None
    models: list[ModelChoice]


class LlmUpdate(Record):
    model: str | None = Field(default=None, max_length=64)
    provider: ProviderId | None = None
    #: Write-only, for ``provider`` (or the current one). Kept in memory; never echoed back.
    api_key: SecretStr | None = None
    clear_api_key: bool = False


def _status(state: State) -> LlmStatus:
    return LlmStatus.model_validate(state.require_engine().router.describe())


@router.get("/llm", response_model=LlmStatus)
async def get_llm(state: State, _: Annotated[Principal, Depends(require(Scope.QUERY))]) -> LlmStatus:
    return _status(state)


@router.put("/llm", response_model=LlmStatus)
async def put_llm(
    body: LlmUpdate, state: State, principal: Annotated[Principal, Depends(require(Scope.CONFIG_WRITE))]
) -> LlmStatus:
    engine = state.require_engine()
    router_ = engine.router
    if body.api_key is not None and body.clear_api_key:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "set a key or clear it, not both")
    if body.model is not None:
        try:
            router_.select_model(body.model)
        except ValueError as exc:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from None
    target = body.provider or router_.provider
    key_change = "unchanged"
    if body.api_key is not None:
        try:
            router_.set_key(target, body.api_key)
        except ValueError as exc:  # the message never contains the key
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from None
        key_change = "set"
    elif body.clear_api_key:
        router_.set_key(target, None)
        key_change = "cleared"
    if body.provider is not None:
        router_.select_provider(body.provider)
    engine.sre.refresh_model()
    after = _status(state)
    state.audit.append(
        actor=principal.key_id,
        role=principal.role.value,
        hospital_tenant_id=principal.hospital_tenant_id,
        action="llm.update",
        target=after.model,
        detail={"model": after.model, "provider": after.provider, "key": key_change, "key_for": target},
    )
    return after
