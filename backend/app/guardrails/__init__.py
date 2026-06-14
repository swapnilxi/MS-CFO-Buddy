"""
Open-source guardrails for CFO Buddy.

Two layers, both shipped:

1. Built-in regex / heuristic scanners (zero install footprint, runs out
   of the box on local). These cover the common cases for a finance
   assistant: prompt injection attempts, secret leakage, PII echoing,
   oversized prompts, refusal-style hallucinations.

2. Optional bridge into `llm-guard` (Protect AI's MIT-licensed scanner
   library) when it's installed. We don't add it to the default
   requirements because it pulls heavy ML models on first run; ops
   teams can enable it by installing the package and setting
   GUARDRAILS_USE_LLM_GUARD=1.

The engine is fail-open by default — if a scanner raises, we log and
continue — so an unhappy guardrail can't take the whole turn down. Set
GUARDRAILS_BLOCK_ON_FAIL=1 to flip to fail-closed.
"""

from .scanner import (
    GuardrailEngine,
    GuardrailResult,
    GuardrailViolation,
    get_engine,
    scan_input,
    scan_output,
)
from .signals import (
    record_decision,
    take_last_decision,
    peek_last_decision,
    clear_decision,
)

__all__ = [
    "GuardrailEngine",
    "GuardrailResult",
    "GuardrailViolation",
    "get_engine",
    "scan_input",
    "scan_output",
    "record_decision",
    "take_last_decision",
    "peek_last_decision",
    "clear_decision",
]
