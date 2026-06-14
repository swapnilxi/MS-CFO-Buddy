"""
RAG LLM provider: Bedrock DeepSeek v3.2 (primary) → Ollama Qwen 2.5 (fallback).

Used both by RAG-augmented chat turns and by the agent registry — agents take
a `llm_fn(messages) -> str` callable, so `chat()` below is drop-in compatible
with the existing `llm_chat` signature in main.py.

Bedrock is called via the Converse API (provider-agnostic request shape), so
the same code path works if the model id is swapped to another Bedrock LLM
(Claude, Mistral, Llama, etc.). On any Bedrock failure — throttling, region
unavailability, expired creds — we fall through to a local Ollama call so the
agent loop keeps making progress instead of returning a 5xx.

Env vars:
    BEDROCK_DEEPSEEK_MODEL_ID   — Bedrock model id; default below
    AWS_REGION                  — Bedrock region; default us-east-1
    BEDROCK_MAX_TOKENS          — max output tokens; default 8192 for accuracy
    DEEPSEEK_THINKING_ENABLED   — enable DeepSeek thinking mode; default true
    DEEPSEEK_REASONING_EFFORT   — reasoning effort; default high
    OLLAMA_FALLBACK_MODEL       — Ollama model id; default qwen2.5
    OLLAMA_HOST                 — Ollama base URL; default http://localhost:11434
"""

from __future__ import annotations

import os
import logging
from typing import Callable

logger = logging.getLogger("rag_engine")


BEDROCK_DEEPSEEK_MODEL_ID = os.getenv(
    "BEDROCK_DEEPSEEK_MODEL_ID",
    "deepseek.v3.2",
)
BEDROCK_REGION     = os.getenv("AWS_REGION", "us-east-1")
BEDROCK_MAX_TOKENS = int(os.getenv("BEDROCK_MAX_TOKENS", "8192"))
DEEPSEEK_THINKING_ENABLED = os.getenv("DEEPSEEK_THINKING_ENABLED", "true").lower() not in {
    "0",
    "false",
    "no",
    "off",
}
DEEPSEEK_REASONING_EFFORT = os.getenv("DEEPSEEK_REASONING_EFFORT", "high")

ACCURACY_SYSTEM_PROMPT = (
    "Accuracy is more important than speed. Work through the problem carefully "
    "before answering, verify calculations against the provided context, and "
    "state only the final reasoning summary, calculations, assumptions, and "
    "source-grounded answer. Do not expose private chain-of-thought."
)

OLLAMA_FALLBACK_MODEL = os.getenv("OLLAMA_FALLBACK_MODEL", "qwen2.5")
OLLAMA_HOST           = os.getenv("OLLAMA_HOST", "http://localhost:11434")


class RagLLMService:
    """Bedrock-DeepSeek-primary, Ollama-Qwen-fallback LLM client.

    Clients are lazy so importing this module costs nothing if neither
    backend is actually invoked (e.g. in tests that stub `chat`)."""

    def __init__(
        self,
        bedrock_model_id: str | None = None,
        region: str | None = None,
        ollama_model: str | None = None,
        ollama_host: str | None = None,
        max_tokens: int | None = None,
    ):
        self.bedrock_model_id = bedrock_model_id or BEDROCK_DEEPSEEK_MODEL_ID
        self.region           = region or BEDROCK_REGION
        self.ollama_model     = ollama_model or OLLAMA_FALLBACK_MODEL
        self.ollama_host      = ollama_host or OLLAMA_HOST
        self.max_tokens       = max_tokens or BEDROCK_MAX_TOKENS
        self.thinking_enabled = DEEPSEEK_THINKING_ENABLED
        self.reasoning_effort = DEEPSEEK_REASONING_EFFORT
        self._bedrock = None
        self._ollama = None

    @property
    def bedrock(self):
        if self._bedrock is None:
            import boto3
            self._bedrock = boto3.client("bedrock-runtime", region_name=self.region)
        return self._bedrock

    @property
    def ollama(self):
        if self._ollama is None:
            import ollama
            self._ollama = ollama.Client(host=self.ollama_host)
        return self._ollama

    def chat(self, messages: list[dict]) -> str:
        """Try Bedrock DeepSeek; on any failure, fall back to Ollama Qwen.

        `messages` is the standard [{role, content}] list with roles
        "system", "user", "assistant". Returns the assistant text only.

        A Bedrock call that succeeds but returns an empty string (e.g.
        DeepSeek thinking-mode burning the whole token budget on
        reasoning blocks and emitting no visible text) is treated as a
        soft failure and routed through the Ollama fallback, so callers
        never see a 0-char "success"."""
        try:
            out = self._chat_bedrock(messages)
        except Exception as exc:
            logger.warning(
                f"[rag-llm] Bedrock {self.bedrock_model_id} failed ({exc!s}); "
                f"falling back to Ollama {self.ollama_model}"
            )
            out = self._chat_ollama(messages)
            logger.info(
                f"[rag-llm] ✓ ollama/{self.ollama_model} answered "
                f"({len(out or '')} chars) [fallback: bedrock-exception]"
            )
            return out

        if not (out or "").strip():
            logger.warning(
                f"[rag-llm] Bedrock {self.bedrock_model_id} returned empty "
                f"text after all retries; falling back to Ollama "
                f"{self.ollama_model}"
            )
            out = self._chat_ollama(messages)
            logger.info(
                f"[rag-llm] ✓ ollama/{self.ollama_model} answered "
                f"({len(out or '')} chars) [fallback: bedrock-empty]"
            )
            return out

        logger.info(
            f"[rag-llm] ✓ bedrock/{self.bedrock_model_id} answered "
            f"({len(out)} chars)"
        )
        return out

    @staticmethod
    def _summarize_blocks(parts: list) -> list[str]:
        """Return a sorted list of the distinct block keys present in a
        Converse `content` array. Used to log *what* came back when the
        extracted text is empty — e.g. `['reasoningContent']` tells us
        the model spent its whole budget thinking and never wrote an
        answer block."""
        keys: set[str] = set()
        for p in parts or []:
            if isinstance(p, dict) and p:
                keys.add(next(iter(p.keys())))
            else:
                keys.add("?")
        return sorted(keys)

    @staticmethod
    def _extract_text(resp: dict) -> tuple[str, list]:
        parts = resp.get("output", {}).get("message", {}).get("content", []) or []
        text = "".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
        return text, parts

    def _chat_bedrock(self, messages: list[dict]) -> str:
        # Converse API separates system prompts from the conversation turns
        # and accepts a uniform schema across Bedrock model providers.
        system_chunks = [{"text": ACCURACY_SYSTEM_PROMPT}] + [
            {"text": m["content"]} for m in messages if m.get("role") == "system"
        ]
        turns = [
            {"role": m["role"], "content": [{"text": m["content"]}]}
            for m in messages if m.get("role") in ("user", "assistant")
        ]

        kwargs = {
            "modelId": self.bedrock_model_id,
            "messages": turns,
            "inferenceConfig": {"maxTokens": self.max_tokens},
        }
        if system_chunks:
            kwargs["system"] = system_chunks
        thinking_in_use = False
        if self.thinking_enabled:
            kwargs["additionalModelRequestFields"] = {
                "thinking": {"type": "enabled"},
                "reasoning_effort": self.reasoning_effort,
            }
            thinking_in_use = True

        try:
            resp = self.bedrock.converse(**kwargs)
        except Exception:
            if not thinking_in_use:
                raise
            logger.warning(
                "[rag-llm] DeepSeek thinking fields were rejected by Bedrock; "
                "retrying without model-specific thinking parameters."
            )
            kwargs.pop("additionalModelRequestFields", None)
            thinking_in_use = False
            resp = self.bedrock.converse(**kwargs)

        text, parts = self._extract_text(resp)

        # Thinking-mode-on-long-prompts failure mode: DeepSeek consumes
        # the entire token budget on reasoning blocks and returns valid
        # output with no text block (e.g. the satisfaction endpoint's
        # 6k-char prompt + strict JSON schema). Detect that here and
        # retry once without thinking so the caller gets actual JSON.
        if not text and thinking_in_use:
            logger.warning(
                f"[rag-llm] bedrock/{self.bedrock_model_id} returned empty text "
                f"with thinking enabled (blocks={self._summarize_blocks(parts)}); "
                f"retrying without thinking mode."
            )
            kwargs.pop("additionalModelRequestFields", None)
            thinking_in_use = False
            resp = self.bedrock.converse(**kwargs)
            text, parts = self._extract_text(resp)

        if not text:
            # Surface what shapes Bedrock actually returned so an empty
            # response is debuggable from the logs alone instead of
            # requiring a packet capture.
            logger.warning(
                f"[rag-llm] bedrock/{self.bedrock_model_id} returned empty text "
                f"(blocks={self._summarize_blocks(parts)}); caller will fall back."
            )

        return text

    def _chat_ollama(self, messages: list[dict]) -> str:
        resp = self.ollama.chat(model=self.ollama_model, messages=messages)
        return resp["message"]["content"]


class DeepSeekLLMService:
    """DeepSeek-based LLM client for high-performance reasoning."""
    
    def __init__(
        self,
        model_id: str | None = None,
        max_tokens: int | None = None,
    ):
        self.model_id = model_id or os.getenv("DEEPSEEK_MODEL_ID", "deepseek-chat")
        self.max_tokens = max_tokens or BEDROCK_MAX_TOKENS
        self._client = None
        
    @property
    def client(self):
        if self._client is None:
            import openai
            self._client = openai.OpenAI(
                api_key=os.getenv("DEEPSEEK_API_KEY"),
                base_url="https://api.deepseek.com"
            )
        return self._client
        
    def chat(self, messages: list[dict]) -> str:
        """Call DeepSeek API for completion."""
        try:
            resp = self.client.chat.completions.create(
                model=self.model_id,
                messages=messages,
                max_tokens=self.max_tokens,
                temperature=0.2
            )
            text = resp.choices[0].message.content
            logger.info(f"[rag-llm] ✓ deepseek/{self.model_id} answered ({len(text)} chars)")
            return text
        except Exception as exc:
            logger.error(f"[rag-llm] DeepSeek {self.model_id} failed: {exc}")
            return f"Error from DeepSeek: {exc}"


_default: RagLLMService | DeepSeekLLMService | None = None


def default_rag_llm() -> RagLLMService | DeepSeekLLMService:
    global _default
    if _default is None:
        provider = os.getenv("LLM_PROVIDER", "bedrock").lower()
        if provider == "deepseek":
            _default = DeepSeekLLMService()
        else:
            _default = RagLLMService()
    return _default


def chat(messages: list[dict]) -> str:
    """Module-level convenience — same signature as `main.llm_chat`."""
    return default_rag_llm().chat(messages)


def as_llm_fn() -> Callable[[list[dict]], str]:
    """Return a callable suitable for `build_registry(llm_fn=...)`."""
    return default_rag_llm().chat
