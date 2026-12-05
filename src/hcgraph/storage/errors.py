"""Errors raised by every storage backend."""

from __future__ import annotations


class NotFoundError(KeyError):
    """The addressed blob does not exist.

    Graph point reads do not raise it: a missing record is ``None`` (or is left
    out of a list), because "not there" is an expected answer during traversal.
    """
