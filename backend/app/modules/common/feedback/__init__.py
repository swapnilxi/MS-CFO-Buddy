"""
Thumbs-up / thumbs-down feedback for chat responses + LLM-generated
critique summaries. Both rows persist to a single SQLite file
(backend/data/feedback.sqlite) so the data survives restarts.

Public surface is `store.py` — re-exported here for ergonomics.
"""

from .store import (
    init_db,
    record_vote,
    list_feedback,
    list_critiques,
    record_critique,
    aggregate_stats,
)

__all__ = [
    "init_db",
    "record_vote",
    "list_feedback",
    "list_critiques",
    "record_critique",
    "aggregate_stats",
]
