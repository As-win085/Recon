import re
from typing import List


def split_into_chunks(
    text: str,
    chunk_size: int = 900,
    overlap: int = 150,
) -> List[str]:
    """Split text into overlapping word-based chunks.

    chunk_size and overlap are measured in words.
    """
    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than zero")
    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must be >= 0 and < chunk_size")

    # Normalize excessive whitespace.
    text = re.sub(r"\s+", " ", text).strip()

    if not text:
        return []

    words = text.split(" ")
    if len(words) <= chunk_size:
        return [text]

    chunks: List[str] = []
    start = 0

    while start < len(words):
        end = start + chunk_size
        chunk_words = words[start:end]
        chunk_text = " ".join(chunk_words)
        chunks.append(chunk_text)

        # Move start forward, with overlap
        start = end - overlap
        if start <= 0:
            start = 0  # Prevent infinite loop at the very end
        if start >= len(words):
            break

    return chunks