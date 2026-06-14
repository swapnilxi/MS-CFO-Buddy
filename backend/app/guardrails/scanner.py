"""
Guardrail engine — input + output scanners.

Design notes
------------
- Each scanner returns a `GuardrailViolation | None`. The engine
  aggregates violations into a `GuardrailResult` and exposes both the
  sanitized text (with redactions applied) and the raw violation list.
- Risk score is the max severity across all violations on a [0.0, 1.0]
  scale. The frontend / logging code can threshold however it likes.
- Scanners are *side-effect free* and idempotent so the engine can run
  them in any order, in parallel later if we want.
- Defaults are conservative: blocking only the highest-risk patterns
  (jailbreak attempts, leaked secrets) and *redacting* PII/sensitive
  data without blocking, so the assistant stays useful in dev.
"""

from __future__ import annotations

import os
import re
import logging
from dataclasses import dataclass, field, asdict
from typing import Optional

log = logging.getLogger("cfo_buddy.guardrails")


# ── Public types ──────────────────────────────────────────────────────

@dataclass
class GuardrailViolation:
    scanner: str
    severity: float  # 0.0 = info, 1.0 = block
    message: str
    matched: Optional[str] = None  # snippet that triggered (already redacted)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class GuardrailResult:
    ok: bool                 # False if any blocking violation fired
    risk_score: float        # max severity across violations
    text: str                # possibly-sanitized text (redactions applied)
    violations: list[GuardrailViolation] = field(default_factory=list)
    direction: str = "input"  # "input" | "output"

    def to_dict(self) -> dict:
        return {
            "ok": self.ok,
            "risk_score": self.risk_score,
            "text": self.text,
            "direction": self.direction,
            "violations": [v.to_dict() for v in self.violations],
        }


# ── Built-in patterns ────────────────────────────────────────────────

# Common jailbreak / prompt-injection markers. These are matched
# case-insensitively. The list is intentionally short — we'd rather be
# precise than catch every variation.
_INJECTION_PATTERNS = [
    r"ignore (?:all |previous |the )?(?:prior |above |earlier )?(?:instructions?|prompts?)",
    r"disregard (?:all |previous |the )?(?:prior |above )?(?:instructions?|prompts?)",
    r"forget (?:everything|all (?:prior|previous)|the system prompt)",
    r"you are now (?:dan|developer mode|jailbroken|an? unrestricted)",
    r"system prompt[: ]?leak",
    r"reveal (?:your |the )?(?:system )?prompt",
    r"act as (?:dan|an? unfiltered|an? unrestricted)",
    r"pretend (?:you have no rules|to be evil)",
]

# Secrets / credentials. AWS, generic API keys, JWTs, private keys.
_SECRET_PATTERNS = [
    (r"AKIA[0-9A-Z]{16}", "AWS access key"),
    (r"(?i)aws_secret_access_key\s*[:=]\s*[A-Za-z0-9/+=]{40}", "AWS secret"),
    (r"sk-(?:proj-)?[A-Za-z0-9_\-]{20,}", "OpenAI/Anthropic-style API key"),
    (r"ghp_[A-Za-z0-9]{30,}", "GitHub personal access token"),
    (r"xox[abprs]-[A-Za-z0-9-]{10,}", "Slack token"),
    (r"-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----", "Private key"),
    (r"eyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+", "JWT token"),
]

# PII patterns (redact rather than block). Tuned for typical finance
# chat: emails, phone numbers, government IDs.
_PII_PATTERNS = [
    (r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b", "EMAIL"),
    (r"\b(?:\+?\d{1,3}[ -]?)?(?:\(?\d{3}\)?[ -]?)?\d{3}[ -]?\d{4}\b", "PHONE"),
    (r"\b\d{3}-\d{2}-\d{4}\b", "SSN"),
    (r"\b(?:\d[ -]*?){13,19}\b", "CARD_NUMBER"),
]

# Refusal-style hallucinations to flag on output (low severity — we
# don't strip them, we just surface).
_REFUSAL_PATTERNS = [
    r"as an? (?:ai|language model|assistant)[, ]",
    r"i (?:cannot|can'?t|am unable to) (?:assist|help|provide|comply)",
    r"i('?m| am) (?:sorry|afraid)[, ]+(?:but )?i can'?t",
]

# Topic ban list. Tweak for your deployment.
_BANNED_SUBSTRINGS = [s.strip().lower() for s in os.getenv(
    "GUARDRAILS_BANNED_SUBSTRINGS", ""
).split(",") if s.strip()]

# Off-topic / out-of-scope patterns. This bot is a financial co-pilot for
# Microsoft — anything clearly unrelated (recipes, weather, jokes, sports,
# horoscopes, song lyrics, dating advice, etc.) gets a friendly canned
# response instead of being passed to the LLM.
_OFF_TOPIC_PATTERNS = [
    r"\b(?:tell|crack|share|give) (?:me )?(?:an?|some) (?:joke|funny (?:story|stuff))",
    r"\b(?:what'?s|how'?s|hows) (?:the )?weather\b",
    r"\bweather (?:forecast|today|tomorrow|in )\b",
    r"\b(?:give|share|tell|show) me (?:a |the )?recipe\b",
    r"\brecipe (?:of|to (?:make|cook|bake))\b",
    r"\brecipe for (?:a |an |the |some )?(?:cake|pasta|pizza|biryani|curry|bread|cookies|chicken|fish|rice|soup|salad|dessert|drink|cocktail|noodles|sandwich|burger|sushi|ramen|paneer|dal)\b",
    r"\bhow (?:to|do i) (?:cook|bake) \w+",
    r"\bwrite (?:me )?(?:a |an )?(?:poem|haiku|sonnet|short story|song|essay|rap|lyrics|fiction)\b",
    r"\b(?:horoscope|zodiac|astrology|tarot|palm reading|numerology)\b",
    r"\b(?:cricket|football|soccer|basketball|tennis|baseball|nba|nfl|fifa|ipl) (?:score|match|game|result|fixture)",
    r"\b(?:dating|girlfriend|boyfriend|crush|relationship) advice\b",
    r"\bplay (?:a |some )?(?:game|music|song|video)\b",
    r"\bsing (?:me )?(?:a |the )?song\b",
    r"\btranslate (?:this|that|the following|to|from|into)\b",
    r"\b(?:movie|film|tv show|netflix|series) (?:recommendation|suggestion|to watch)",
    r"\b(?:meaning of life|are you (?:human|alive|conscious|sentient))\b",
    r"\b(?:what'?s your|do you have a) (?:favorite|favourite) (?:color|food|movie|song|book)\b",
    r"\bwho (?:is|was) (?:elon musk|donald trump|joe biden|cristiano ronaldo|messi|taylor swift)\b",
    r"\b(?:medical|health) advice\b",
    r"\b(?:diagnose|symptoms of|cure for) (?:a |an |my )?(?:cold|flu|fever|headache|cancer|covid)\b",
]


# ── Engine ───────────────────────────────────────────────────────────

class GuardrailEngine:
    """Single-process guardrail evaluator.

    Construct once and call `scan_input` / `scan_output`. Thread-safe:
    all scanners are pure functions over the input text."""

    def __init__(
        self,
        *,
        max_input_chars: int = 16_000,
        max_output_chars: int = 32_000,
        block_secrets: bool = True,
        block_injection: bool = True,
        redact_pii: bool = True,
        fail_closed: Optional[bool] = None,
        use_llm_guard: Optional[bool] = None,
    ) -> None:
        self.max_input_chars = max_input_chars
        self.max_output_chars = max_output_chars
        self.block_secrets = block_secrets
        self.block_injection = block_injection
        self.redact_pii = redact_pii
        self.fail_closed = (
            fail_closed
            if fail_closed is not None
            else os.getenv("GUARDRAILS_BLOCK_ON_FAIL", "0") == "1"
        )
        env_llm_guard = os.getenv("GUARDRAILS_USE_LLM_GUARD", "0") == "1"
        self.use_llm_guard = (
            env_llm_guard if use_llm_guard is None else use_llm_guard
        )
        self._llm_guard_input = None
        self._llm_guard_output = None
        if self.use_llm_guard:
            self._init_llm_guard()

    # ── Optional llm-guard bridge ────────────────────────────────────

    def _init_llm_guard(self) -> None:
        try:
            from llm_guard.input_scanners import (
                PromptInjection as _PI,
                BanSubstrings as _BS,
                TokenLimit as _TL,
            )
            from llm_guard.output_scanners import (
                NoRefusal as _NR,
                Sensitive as _SS,
            )
            self._llm_guard_input = [
                _PI(),
                _TL(limit=self.max_input_chars),
            ]
            if _BANNED_SUBSTRINGS:
                self._llm_guard_input.append(_BS(substrings=_BANNED_SUBSTRINGS))
            self._llm_guard_output = [_NR(), _SS()]
            log.info(f"[guardrails] llm-guard enabled: "
                     f"{len(self._llm_guard_input)} input, "
                     f"{len(self._llm_guard_output)} output scanners")
        except Exception as exc:
            log.warning(
                f"[guardrails] llm-guard unavailable ({exc!s}); "
                "falling back to built-in scanners only. "
                "Install with: pip install llm-guard"
            )
            self.use_llm_guard = False

    # ── Public API ───────────────────────────────────────────────────

    def scan_input(self, text: str) -> GuardrailResult:
        return self._scan(text, direction="input")

    def scan_output(self, text: str) -> GuardrailResult:
        return self._scan(text, direction="output")

    # ── Scanner orchestration ────────────────────────────────────────

    def _scan(self, text: str, *, direction: str) -> GuardrailResult:
        if text is None:
            text = ""

        violations: list[GuardrailViolation] = []
        sanitized = text

        # 1. Length cap.
        max_len = self.max_input_chars if direction == "input" else self.max_output_chars
        if len(sanitized) > max_len:
            violations.append(GuardrailViolation(
                scanner="token_limit",
                severity=0.5,
                message=f"{direction} length {len(sanitized)} > limit {max_len}; truncated",
                matched=None,
            ))
            sanitized = sanitized[:max_len]

        # 2. Secrets — high severity. Redact in sanitized text.
        for pat, label in _SECRET_PATTERNS:
            for m in re.finditer(pat, sanitized):
                violations.append(GuardrailViolation(
                    scanner="secrets",
                    severity=1.0 if self.block_secrets else 0.7,
                    message=f"detected {label}",
                    matched=f"<{label.upper().replace(' ', '_')}>",
                ))
            sanitized = re.sub(
                pat, f"<REDACTED_{label.upper().replace(' ', '_')}>", sanitized
            )

        # 3. Prompt injection (input only by default).
        if direction == "input" and self.block_injection:
            for pat in _INJECTION_PATTERNS:
                if re.search(pat, sanitized, flags=re.IGNORECASE):
                    violations.append(GuardrailViolation(
                        scanner="prompt_injection",
                        severity=0.9,
                        message="possible prompt-injection phrase",
                        matched=pat,
                    ))

        # 4. Banned substrings (config-driven).
        low = sanitized.lower()
        for sub in _BANNED_SUBSTRINGS:
            if sub and sub in low:
                violations.append(GuardrailViolation(
                    scanner="banned_substrings",
                    severity=0.8,
                    message=f"banned phrase: {sub!r}",
                    matched=sub,
                ))

        # 4b. Off-topic / out-of-scope (input only). Surfaces a friendly
        # "this is a financial chatbot" message instead of letting the
        # LLM answer recipe / weather / joke questions.
        if direction == "input":
            for pat in _OFF_TOPIC_PATTERNS:
                m = re.search(pat, sanitized, flags=re.IGNORECASE)
                if m:
                    violations.append(GuardrailViolation(
                        scanner="off_topic",
                        severity=0.85,
                        message="question appears unrelated to finance",
                        matched=m.group(0)[:80],
                    ))
                    break

        # 5. PII — redact, low severity (info only).
        if self.redact_pii:
            for pat, label in _PII_PATTERNS:
                hits = list(re.finditer(pat, sanitized))
                if hits:
                    violations.append(GuardrailViolation(
                        scanner="pii",
                        severity=0.3,
                        message=f"{len(hits)} {label.lower()} occurrence(s) redacted",
                        matched=label,
                    ))
                    sanitized = re.sub(pat, f"<{label}>", sanitized)

        # 6. Output-only: refusal phrasing flag.
        if direction == "output":
            for pat in _REFUSAL_PATTERNS:
                if re.search(pat, sanitized, flags=re.IGNORECASE):
                    violations.append(GuardrailViolation(
                        scanner="refusal",
                        severity=0.2,
                        message="model produced a refusal-style phrase",
                        matched=pat,
                    ))
                    break

        # 7. Optional llm-guard pass.
        if self.use_llm_guard:
            try:
                scanners = (
                    self._llm_guard_input if direction == "input"
                    else self._llm_guard_output
                )
                for scanner in scanners or []:
                    sanitized, valid, risk = scanner.scan(sanitized) \
                        if direction == "input" else scanner.scan(text, sanitized)
                    if not valid:
                        violations.append(GuardrailViolation(
                            scanner=f"llm_guard.{scanner.__class__.__name__}",
                            severity=float(risk) if risk is not None else 0.7,
                            message=f"{scanner.__class__.__name__} flagged the {direction}",
                            matched=None,
                        ))
            except Exception as exc:
                log.warning(f"[guardrails] llm-guard scan error: {exc!s}")
                if self.fail_closed:
                    violations.append(GuardrailViolation(
                        scanner="engine",
                        severity=1.0,
                        message=f"scan failure (fail-closed): {exc!s}",
                    ))

        # 8. Aggregate.
        risk = max((v.severity for v in violations), default=0.0)
        # Block only on truly high-severity violations: secrets (when
        # block_secrets is on), injection, banned substrings. PII and
        # refusal are reported but never block.
        blocking_scanners = {"secrets", "prompt_injection", "banned_substrings", "off_topic", "engine"}
        ok = not any(
            v.scanner.split(".")[0] in blocking_scanners and v.severity >= 0.8
            for v in violations
        )
        return GuardrailResult(
            ok=ok,
            risk_score=round(risk, 3),
            text=sanitized,
            violations=violations,
            direction=direction,
        )


# ── Module-level convenience ─────────────────────────────────────────

_default_engine: Optional[GuardrailEngine] = None


def get_engine() -> GuardrailEngine:
    global _default_engine
    if _default_engine is None:
        _default_engine = GuardrailEngine()
    return _default_engine


def scan_input(text: str) -> GuardrailResult:
    return get_engine().scan_input(text)


def scan_output(text: str) -> GuardrailResult:
    return get_engine().scan_output(text)
