"""Base types shared by every stored or transmitted record.

Every record carries ``schema_version`` so stored data can be upgraded in place
(see ``hcgraph.versioning``). Bump ``SCHEMA_VERSION`` on any breaking change and
add an upgrade function.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

SCHEMA_VERSION = 1

#: Tenant used for documents every hospital may read (regulation, public guidelines).
SHARED_TENANT = "shared"

#: Not a tenant: the graph an admin reads, the shared library plus every active hospital's own
#: documents (ADR 0013). Reserved, so no hospital can be onboarded under this ID.
ALL_HOSPITALS = "all_hospitals"

TenantId = Annotated[str, StringConstraints(pattern=r"^[a-z0-9][a-z0-9_-]{1,62}$")]


def utcnow() -> datetime:
    return datetime.now(UTC)


class Record(BaseModel):
    """Base for every contract model: versioned, and unknown fields are rejected."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    schema_version: int = Field(default=SCHEMA_VERSION, ge=1)
