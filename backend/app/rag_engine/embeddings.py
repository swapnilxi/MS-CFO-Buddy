"""
AWS Bedrock Titan Embed v2 client.

Single source of truth for embedding generation across the backend.
The voice_engine ingestion pipeline re-imports `EmbeddingService` from here
so there is no duplication.

Model: amazon.titan-embed-text-v2:0 — 1024-dim, L2-normalised, single-text
invoke API. The Bedrock client is lazy-initialised so importing this module
does not require AWS creds.
"""

import os
import json
import logging

import boto3

logger = logging.getLogger("rag_engine")


EMBEDDING_MODEL_ID = os.getenv("BEDROCK_EMBED_MODEL", "amazon.titan-embed-text-v2:0")
EMBEDDING_DIMENSION = int(os.getenv("EMBEDDING_DIM", "1024"))
EMBEDDING_REGION = os.getenv("AWS_REGION", "us-east-1")

# Bedrock Titan rejects very long inputs; ~5k tokens ≈ 20k chars is a safe cap.
_INPUT_CHAR_LIMIT = 20000


class EmbeddingService:
    """Generate 1024-dim Bedrock Titan embeddings."""

    def __init__(self, region: str | None = None):
        self.region = region or EMBEDDING_REGION
        self._client = None

    @property
    def client(self):
        if self._client is None:
            self._client = boto3.client("bedrock-runtime", region_name=self.region)
        return self._client

    def generate_embedding(self, text: str) -> list[float]:
        """Return a single 1024-dim embedding for `text`."""
        body = json.dumps({
            "inputText": text[:_INPUT_CHAR_LIMIT],
            "dimensions": EMBEDDING_DIMENSION,
            "normalize": True,
        })

        response = self.client.invoke_model(
            modelId=EMBEDDING_MODEL_ID,
            contentType="application/json",
            accept="application/json",
            body=body,
        )
        payload = json.loads(response["body"].read())
        return payload["embedding"]

    def generate_embeddings(self, texts: list[str]) -> list[list[float]]:
        """Sequentially embed a batch. On per-item failure, fall back to a
        zero vector so the caller can still persist a row and we don't lose
        the whole upload to a transient Bedrock hiccup."""
        out: list[list[float]] = []
        for i, text in enumerate(texts):
            try:
                out.append(self.generate_embedding(text))
            except Exception as exc:
                logger.error(f"[rag] embed failed on chunk {i}: {exc}")
                out.append([0.0] * EMBEDDING_DIMENSION)
            if (i + 1) % 10 == 0:
                logger.info(f"[rag] embedded {i + 1}/{len(texts)}")
        logger.info(f"[rag] embedded {len(out)} chunks total")
        return out


class LocalEmbeddingService:
    """Generate embeddings using a local sentence-transformers model.
    Pads to 1024 dimensions to remain compatible with existing pgvector schema."""

    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        self.model_name = model_name
        self._model = None

    @property
    def model(self):
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer
                # Download/load model on first use
                self._model = SentenceTransformer(self.model_name)
            except ImportError:
                logger.error("[rag] sentence-transformers not installed.")
                raise
        return self._model

    def _pad_embedding(self, emb: list[float]) -> list[float]:
        """Pad the embedding to 1024 dimensions."""
        if len(emb) >= EMBEDDING_DIMENSION:
            return emb[:EMBEDDING_DIMENSION]
        return emb + [0.0] * (EMBEDDING_DIMENSION - len(emb))

    def generate_embedding(self, text: str) -> list[float]:
        try:
            # generate embedding (returns numpy array)
            vec = self.model.encode(text).tolist()
            return self._pad_embedding(vec)
        except Exception as exc:
            logger.error(f"[rag] local embed failed: {exc}")
            return [0.0] * EMBEDDING_DIMENSION

    def generate_embeddings(self, texts: list[str]) -> list[list[float]]:
        out = []
        for i, text in enumerate(texts):
            out.append(self.generate_embedding(text))
            if (i + 1) % 10 == 0:
                logger.info(f"[rag] embedded {i + 1}/{len(texts)}")
        logger.info(f"[rag] embedded {len(out)} chunks total")
        return out


# Module-level shared instance — most callers don't need their own.
_default: EmbeddingService | LocalEmbeddingService | None = None


def default_service() -> EmbeddingService | LocalEmbeddingService:
    global _default
    if _default is None:
        provider = os.getenv("LLM_PROVIDER", "bedrock").lower()
        if provider == "deepseek":
            _default = LocalEmbeddingService()
        else:
            _default = EmbeddingService()
    return _default
