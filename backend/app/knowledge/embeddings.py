from typing import Protocol, List, Optional
import hashlib

from openai import AsyncOpenAI

from app.config import Settings


class EmbeddingProvider(Protocol):
    """Protocol defining the embedding provider interface."""

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        ...

    async def embed_query(self, text: str) -> list[float]:
        ...


class OpenAIEmbeddingProvider:
    """OpenAI embedding provider using text-embedding-3-small."""

    def __init__(self):
        if not settings.openai_api_key:
            raise ValueError(
                "OPENAI_API_KEY is required for OpenAI embeddings."
            )
        self.client = AsyncOpenAI(api_key=settings.openai_api_key)
        self.model = settings.embedding_model
        self.dimensions = settings.embedding_dimensions
        self.batch_size = settings.embedding_batch_size

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed a list of documents (batching applied at caller level)."""
        if not texts:
            return []

        embeddings: list[list[float]] = []
        for i in range(0, len(texts), self.batch_size):
            batch = texts[i : i + self.batch_size]
            response = await self.client.embeddings.create(
                model=self.model,
                dimensions=self.dimensions,
                input=batch,
            )
            for data in response.data:
                embeddings.append(data.embedding)
        return embeddings

    async def embed_query(self, text: str) -> list[float]:
        """Embed a single query text."""
        response = await self.client.embeddings.create(
            model=self.model,
            dimensions=self.dimensions,
            input=[text],
        )
        return response.data[0].embedding


class FakeEmbeddingProvider:
    """Fake embedding provider for testing without API calls.

    Produces deterministic but meaningless vectors based on text hash.
    Vectors are signed (range approximately [-1, 1]) to reduce artificial
    similarity between unrelated inputs.
    """

    def __init__(self, dimensions: int = 1536):
        self.dimensions = dimensions

    def _vector(self, text: str) -> list[float]:
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        values = [
            (digest[index % len(digest)] / 127.5) - 1.0
            for index in range(self.dimensions)
        ]
        return values

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vector(t) for t in texts]

    async def embed_query(self, text: str) -> list[float]:
        return self._vector(text)


def get_embedding_provider() -> EmbeddingProvider:
    """Factory function to get the configured embedding provider."""
    provider_name = settings.embedding_provider.lower()

    if provider_name == "openai":
        return OpenAIEmbeddingProvider()
    elif provider_name == "fake":
        return FakeEmbeddingProvider(dimensions=settings.embedding_dimensions)
    else:
        raise ValueError(f"Unknown embedding provider: {provider_name}")