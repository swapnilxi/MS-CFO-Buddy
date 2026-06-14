"""
Voice Engine — Self-contained voice-to-voice conversation module for CFOBuddy.

Provides:
  - /ws WebSocket endpoint for bidirectional audio streaming
  - Amazon Nova Sonic integration via Bedrock
  - Dual memory system (Short-Term TF-IDF + Long-Term FAISS)
  - Document ingestion pipeline (PDF, TXT, DOCX, CSV)
  - RAG-augmented system prompts
"""
