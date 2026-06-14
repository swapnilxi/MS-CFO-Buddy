"""
services/ — Organized CFO Core service modules.

This package splits the original monolithic service.py into:
  - financial_math_service.py  — Pure calculation and parameter extraction
  - llm_rag_service.py         — LLM interaction and RAG retrieval
  - evaluation_service.py      — High-level financial evaluation orchestrator

The EvaluationService inherits from LLMRagService which inherits from
FinancialMathService, so it has access to ALL methods from the original
CFOBuddyService class.

For backward compatibility, CFOBuddyService is re-exported from here.
"""

from .evaluation_service import EvaluationService

# Backward-compatible alias: any code importing CFOBuddyService
# will get the full EvaluationService (which inherits all methods).
CFOBuddyService = EvaluationService

__all__ = ["CFOBuddyService", "EvaluationService"]
