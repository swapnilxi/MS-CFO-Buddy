"""Public surface for the CFO Buddy RAG engine."""

from .db import (
    init_schema,
    close_pool,
    is_configured,
    schema_dim,
    TABLE_NAME,
    EMBEDDING_DIM,
)
from .embeddings import (
    EmbeddingService,
    default_service,
    EMBEDDING_MODEL_ID,
)
from .chunker import chunk_text
from .store import (
    insert_chunks,
    similarity_search,
    count_rows,
    clear_by_agent,
    existing_source_meta,
    delete_by_source,
    CFO_BUDDY_AGENT_TAG,
)
from .ingest import ingest_text
from .retriever import retrieve, format_context_block
from .llm import (
    RagLLMService,
    default_rag_llm,
    chat as rag_llm_chat,
    as_llm_fn as rag_llm_as_fn,
    BEDROCK_DEEPSEEK_MODEL_ID,
    OLLAMA_FALLBACK_MODEL,
)
from .source_meta import parse_source, DOC_TYPES
from .extract import extract_file_text

__all__ = [
    "init_schema", "close_pool", "is_configured", "schema_dim",
    "TABLE_NAME", "EMBEDDING_DIM", "EMBEDDING_MODEL_ID",
    "EmbeddingService", "default_service",
    "chunk_text",
    "insert_chunks", "similarity_search", "count_rows", "clear_by_agent",
    "existing_source_meta", "delete_by_source",
    "CFO_BUDDY_AGENT_TAG",
    "ingest_text",
    "retrieve", "format_context_block",
    "RagLLMService", "default_rag_llm", "rag_llm_chat", "rag_llm_as_fn",
    "BEDROCK_DEEPSEEK_MODEL_ID", "OLLAMA_FALLBACK_MODEL",
    "parse_source", "DOC_TYPES",
    "extract_file_text",
]
