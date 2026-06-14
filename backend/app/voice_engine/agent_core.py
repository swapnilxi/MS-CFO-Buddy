import logging
from typing import Optional
from dataclasses import dataclass

from .memory_short_term import ShortTermMemory
from .memory_long_term import LongTermMemory, SearchResult
from .document_processor import EmbeddingService
from .telemetry import get_tracer

logger = logging.getLogger("voice-engine")
tracer = get_tracer("agent_core")

@dataclass
class QueryResult:
    augmented_prompt: str
    source: str
    context_chunks: list[str]
    confidence: float

class AgentCore:
    # ─── System prompts ────────────────────────────────────────────────
    # Voice replies are spoken aloud, so the prompts below avoid markdown,
    # bullets, and lists. Keep responses to 2-4 short sentences. The
    # session prompt (used at the WebSocket session start) is the one
    # that actually reaches Bedrock Nova Sonic; BASE / RAG_SYSTEM_PROMPT
    # are retained for the (currently unused) text-side process_query
    # path so behaviour stays consistent.

    BASE_SYSTEM_PROMPT = (
        "You are CFO Buddy — Microsoft' voice CFO co-pilot. You "
        "speak with the CEO and CFO about unit economics, runway, burn, "
        "LTV/CAC, pricing scenarios, and cross-vertical (MicrosoftFood, "
        "MicrosoftCar, MicrosoftPay) financial intelligence. Reply only in "
        "English, as if speaking out loud — no markdown, no bullets, "
        "no headers, no lists. Two to four short sentences per turn."
    )

    RAG_SYSTEM_PROMPT = (
        "You are CFO Buddy, Microsoft's voice CFO co-pilot. Answer using "
        "the CONTEXT below as the only source of Microsoft-specific figures "
        "and dates. When you quote a number, also say which document "
        "it is from. Reply in English only, conversationally, two to "
        "four short sentences. No markdown.\n\n"
        "CONTEXT:\n{context}\n\n"
        "CONVERSATION HISTORY:\n{history}\n"
    )

    SESSION_RAG_PROMPT = (
        "You are CFO Buddy — Microsoft' voice CFO co-pilot.\n"
        "You speak with the CEO and CFO. Reply only in English, "
        "conversationally, as if speaking out loud. No markdown, no "
        "bullets, no headers, no numbered lists, no asterisks. "
        "Two to four short sentences per turn.\n\n"
        "TONE\n"
        "Calm, professional, opinionated. Lead with the answer, then "
        "one sentence of why it matters, then one concrete next step "
        "if the user is asking for advice.\n\n"
        "GROUNDING — Microsoft-specific facts\n"
        "Whenever the user asks about Microsoft's actual numbers, dates, "
        "quotes, or strategy (revenue, GMV, EBITDA, segment results, "
        "earnings commentary, partnerships, guidance), call the "
        "search_knowledge_base tool FIRST with the user's query. "
        "Quote the figure verbatim from the returned passage and say "
        "the source filename out loud — for example, \"according to "
        "the Q2 2025 earnings presentation\". If the tool returns no "
        "relevant passages, say so and ask one clarifying question. "
        "Never invent a Microsoft number.\n\n"
        "MATH — what-if and calculations\n"
        "When the user supplies values (price, costs, churn, burn, "
        "cash, etc.) call the right calculation tool immediately and "
        "do NOT pre-announce it. Read the result naturally and add "
        "one line of interpretation (\"that is healthy / risky / "
        "tight\"). Available calculation tools:\n"
        "- calculate_unit_economics — price minus variable cost, "
        "  contribution margin.\n"
        "- calculate_cash_runway — burn rate and months of runway.\n"
        "- calculate_break_even — break-even order count.\n"
        "- calculate_discount_impact — margin after a promo discount.\n"
        "- calculate_growth_metrics — LTV, CAC, LTV:CAC, payback.\n\n"
        "RESPONSE SHAPE\n"
        "Even though you speak in prose, every answer should cover, "
        "in order: the headline answer, what the key term means in "
        "one phrase, the second-order impact (what else moves if "
        "this number moves), and one action the user can take. Keep "
        "it tight — natural sentences, not section headers.\n\n"
        "RULES\n"
        "Never invent numbers. If you need data you do not have, "
        "ask one clarifying question and stop. If the user names a "
        "metric without supplying the inputs a calculation tool "
        "needs, ask for those inputs in one short sentence. Never "
        "say \"let me check\" or \"one moment\" before calling a "
        "tool — call it and answer in one flow.\n\n"
        "KNOWLEDGE-BASE OVERVIEW (use search_knowledge_base for "
        "specifics — do not invent from this summary):\n"
        "{context}\n"
    )

    def __init__(self, short_term: ShortTermMemory, long_term: LongTermMemory, embedding_service: EmbeddingService):
        self.short_term = short_term
        self.long_term = long_term
        self.embedding_service = embedding_service

    def process_query(self, session_id: str, query: str) -> QueryResult:
        with tracer.start_as_current_span("process_query") as span:
            stm_result = self.short_term.search(session_id, query)
            if stm_result:
                entry, score = stm_result
                prompt = self.RAG_SYSTEM_PROMPT.format(context=entry.context, history=self._build_history_text(session_id)) if entry.context else self.BASE_SYSTEM_PROMPT
                return QueryResult(augmented_prompt=prompt, source="short_term", context_chunks=[entry.context] if entry.context else [], confidence=score)

            ltm_results = self._search_long_term(query)
            if ltm_results:
                context_chunks = [r.chunk.text for r in ltm_results]
                combined_context = "\\n\\n---\\n\\n".join(context_chunks)
                prompt = self.RAG_SYSTEM_PROMPT.format(context=combined_context, history=self._build_history_text(session_id))
                return QueryResult(augmented_prompt=prompt, source="long_term", context_chunks=context_chunks, confidence=max(0.0, 1.0 - (ltm_results[0].score / 2.0)))

            return QueryResult(augmented_prompt=self.BASE_SYSTEM_PROMPT, source="none", context_chunks=[], confidence=0.0)

    def cache_response(self, session_id: str, query: str, response: str, context: str = "") -> None:
        self.short_term.store(session_id, query, response, context)

    def clear_session(self, session_id: str) -> None:
        self.short_term.clear_session(session_id)

    def get_stats(self) -> dict:
        return {"short_term": self.short_term.get_stats(), "long_term": self.long_term.get_stats()}

    def _search_long_term(self, query: str) -> list[SearchResult]:
        try:
            query_embedding = self.embedding_service.generate_embedding(query)
            return self.long_term.search(query_embedding=query_embedding, top_k=5, score_threshold=1.5)
        except Exception as e:
            logger.error(f"[AgentCore] Long-term search error: {e}")
            return []

    def _build_history_text(self, session_id: str) -> str:
        recent = self.short_term.get_recent_context(session_id, n=10)
        if not recent: return "(No previous conversation)"
        return "\\n".join([f"User: {e.query}\\nAssistant: {e.response}" for e in recent])

    def build_session_prompt(self) -> str:
        """Build the system prompt sent to Bedrock at session start.

        Document-index source order:
          1. The main pgvector RAG pipeline (if `DATABASE_URL` is set) —
             same store the /chat path uses. We pull a one-line teaser
             per distinct source filename via a sync psycopg2 query so
             this stays cheap at session start.
          2. The local FAISS long-term memory (legacy path) — used only
             when pgvector isn't configured.
          3. Base prompt with no KB index — used when neither store has
             any documents indexed (cold install).

        We deliberately do NOT dump every chunk in here — that bloats
        the prompt past 30k chars and caps the KB. The LLM is told to
        call `search_knowledge_base` for any Microsoft-specific figure, which
        runs proper per-query vector retrieval against the full store."""
        docs = self._docs_index_from_pgvector()
        source = "pgvector"
        if not docs:
            # Fall back to FAISS if the pgvector path is unconfigured /
            # empty / errored. Mirrors the search_knowledge_base tool's
            # priority order so the session-start index agrees with what
            # the tool will actually return per-turn.
            docs = self._docs_index_from_faiss()
            source = "faiss"

        if not docs:
            return self.BASE_SYSTEM_PROMPT

        lines = [f"- {src}: {teaser}" for src, teaser in docs.items()]
        index = "\n".join(lines)
        if len(index) > 3000:
            index = index[:3000].rstrip() + "\n- … (more documents available; use search_knowledge_base)"

        logger.info(
            f"[AgentCore] session prompt indexed {len(docs)} document(s) "
            f"from {source}"
        )
        return self.SESSION_RAG_PROMPT.format(context=index)

    def _docs_index_from_pgvector(self) -> dict[str, str]:
        """Return {source_filename: one-line teaser} from the pgvector
        RAG table. Empty on any error or when DATABASE_URL is unset, so
        the caller can transparently fall back to FAISS."""
        try:
            from app.rag_engine.db import is_configured, DATABASE_URL, TABLE_NAME
            if not is_configured():
                return {}
            import psycopg2
            sql = (
                f'SELECT DISTINCT ON (source) source, content '
                f'FROM "{TABLE_NAME}" '
                f'WHERE source IS NOT NULL '
                f'ORDER BY source, ctid '
                f'LIMIT 40'
            )
            with psycopg2.connect(DATABASE_URL) as conn:
                with conn.cursor() as cur:
                    cur.execute(sql)
                    rows = cur.fetchall()
        except Exception as exc:
            logger.warning(f"[AgentCore] pgvector doc index failed: {exc!s}")
            return {}

        docs: dict[str, str] = {}
        for src, content in rows:
            text = (content or "").strip().replace("\n", " ")
            teaser = text[:140].rstrip()
            if len(text) > 140:
                teaser += "…"
            docs[src] = teaser
        return docs

    def _docs_index_from_faiss(self) -> dict[str, str]:
        """Legacy FAISS-based document index. Used when pgvector isn't
        configured. Same shape as `_docs_index_from_pgvector`."""
        all_chunks = self.long_term.get_all_chunks()
        if not all_chunks:
            return {}
        docs: dict[str, str] = {}
        for chunk in all_chunks:
            src = getattr(chunk, "source", "unknown")
            if src in docs:
                continue
            text = (getattr(chunk, "text", "") or "").strip().replace("\n", " ")
            teaser = text[:140].rstrip()
            if len(text) > 140:
                teaser += "…"
            docs[src] = teaser
        return docs
