"""Session-only private-document store for the Compare Response tab.

Nothing in this package writes to pgvector; uploads here live in memory
only and disappear when the session is dropped or the process restarts.
"""
