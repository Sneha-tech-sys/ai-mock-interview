"""Token-based text chunking for RAG documents (not for questions, which are stored whole)."""

from functools import lru_cache

import tiktoken


@lru_cache
def _encoder() -> tiktoken.Encoding:
    # cl100k_base is the tokenizer used by text-embedding-3-small.
    return tiktoken.get_encoding("cl100k_base")


def chunk_text(text: str, chunk_tokens: int = 500, overlap_tokens: int = 50) -> list[str]:
    """Split text into chunks of at most `chunk_tokens` tokens that overlap by `overlap_tokens`."""
    if overlap_tokens >= chunk_tokens:
        raise ValueError("overlap_tokens must be smaller than chunk_tokens")
    enc = _encoder()
    tokens = enc.encode(text)
    if not tokens:
        return []

    chunks: list[str] = []
    step = chunk_tokens - overlap_tokens
    for start in range(0, len(tokens), step):
        piece = enc.decode(tokens[start : start + chunk_tokens]).strip()
        if piece:
            chunks.append(piece)
        if start + chunk_tokens >= len(tokens):
            break
    return chunks
