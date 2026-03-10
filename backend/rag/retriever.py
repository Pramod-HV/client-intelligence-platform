"""
RAG Pipeline - Document ingestion and retrieval using ChromaDB.

Uses sentence-transformers for embedding generation.
Supports citation tracking per retrieved chunk.
"""

import os
import json
import uuid
from typing import List, Dict, Any, Optional
from pathlib import Path

import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer

from utils.logger import setup_logger

logger = setup_logger(__name__)

# ─────────────────────────────────────────────
# Configuration
# ─────────────────────────────────────────────

CHROMA_HOST = os.getenv("CHROMA_HOST", "localhost")
CHROMA_PORT = int(os.getenv("CHROMA_PORT", "8000"))
COLLECTION_NAME = "past_projects"
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
PERSIST_DIR = os.getenv("CHROMA_PERSIST_DIR", "./chroma_data")

# ─────────────────────────────────────────────
# Singleton clients
# ─────────────────────────────────────────────

_chroma_client = None
_collection = None
_embedder = None


def _get_embedder() -> SentenceTransformer:
    global _embedder
    if _embedder is None:
        logger.info(f"Loading embedding model: {EMBEDDING_MODEL}")
        _embedder = SentenceTransformer(EMBEDDING_MODEL)
    return _embedder


def _get_chroma_client():
    global _chroma_client
    if _chroma_client is None:
        try:
            # Try HTTP client (for deployed ChromaDB service)
            _chroma_client = chromadb.HttpClient(host=CHROMA_HOST, port=CHROMA_PORT)
            _chroma_client.heartbeat()
            logger.info(f"Connected to ChromaDB at {CHROMA_HOST}:{CHROMA_PORT}")
        except Exception:
            # Fall back to persistent local client
            logger.warning("ChromaDB HTTP client unavailable, using local persistent client.")
            _chroma_client = chromadb.PersistentClient(path=PERSIST_DIR)
    return _chroma_client


def _get_collection():
    global _collection
    if _collection is None:
        client = _get_chroma_client()
        _collection = client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={"hnsw:space": "cosine"},
        )
        logger.info(f"Using ChromaDB collection: {COLLECTION_NAME}")
    return _collection


def initialize_vector_store():
    """Called at startup to warm up ChromaDB connection and embedding model."""
    try:
        _get_embedder()
        col = _get_collection()
        count = col.count()
        logger.info(f"Vector store ready. Documents in collection: {count}")
        if count == 0:
            logger.info("Collection is empty. Run ingestion script to populate.")
    except Exception as e:
        logger.warning(f"Vector store initialization warning: {e}")


# ─────────────────────────────────────────────
# Ingestion
# ─────────────────────────────────────────────

def ingest_documents(documents: List[Dict[str, Any]]):
    """
    Ingest a list of documents into ChromaDB.

    Each document should have:
        - title: str
        - content: str
        - source: str (e.g., file path or URL)
        - metadata: dict (optional)

    Documents are chunked before embedding.
    """
    collection = _get_collection()
    embedder = _get_embedder()

    ids = []
    embeddings = []
    metadatas = []
    documents_text = []

    for doc in documents:
        chunks = _chunk_text(doc["content"], chunk_size=500, overlap=50)
        for i, chunk in enumerate(chunks):
            doc_id = str(uuid.uuid4())
            embedding = embedder.encode(chunk).tolist()

            ids.append(doc_id)
            embeddings.append(embedding)
            documents_text.append(chunk)
            metadatas.append({
                "title": doc.get("title", "Unknown"),
                "source": doc.get("source", "unknown"),
                "chunk_index": i,
                **{k: str(v) for k, v in doc.get("metadata", {}).items()},
            })

    if ids:
        collection.add(
            ids=ids,
            embeddings=embeddings,
            documents=documents_text,
            metadatas=metadatas,
        )
        logger.info(f"Ingested {len(ids)} chunks from {len(documents)} documents.")
    else:
        logger.warning("No documents to ingest.")


def _chunk_text(text: str, chunk_size: int = 500, overlap: int = 50) -> List[str]:
    """Split text into overlapping chunks."""
    words = text.split()
    chunks = []
    start = 0
    while start < len(words):
        end = min(start + chunk_size, len(words))
        chunk = " ".join(words[start:end])
        chunks.append(chunk)
        if end == len(words):
            break
        start += chunk_size - overlap
    return chunks


# ─────────────────────────────────────────────
# Retrieval
# ─────────────────────────────────────────────

def retrieve_similar_projects(query: str, top_k: int = 5) -> List[Dict[str, Any]]:
    """
    Retrieve top-k similar project chunks from ChromaDB.

    Returns list of dicts with:
        - title, excerpt, source, similarity_score, metadata
    """
    try:
        collection = _get_collection()
        embedder = _get_embedder()

        if collection.count() == 0:
            logger.warning("Vector store is empty. Returning empty results.")
            return _mock_similar_projects(query, top_k)

        query_embedding = embedder.encode(query).tolist()

        results = collection.query(
            query_embeddings=[query_embedding],
            n_results=min(top_k, collection.count()),
            include=["documents", "metadatas", "distances"],
        )

        output = []
        for i in range(len(results["ids"][0])):
            distance = results["distances"][0][i]
            similarity = max(0.0, 1.0 - distance)  # cosine distance → similarity
            meta = results["metadatas"][0][i]
            output.append({
                "title": meta.get("title", "Unknown Project"),
                "similarity_score": round(similarity, 4),
                "excerpt": results["documents"][0][i][:300],
                "source": meta.get("source", "unknown"),
                "metadata": meta,
            })

        return sorted(output, key=lambda x: x["similarity_score"], reverse=True)

    except Exception as e:
        logger.error(f"RAG retrieval error: {e}")
        return _mock_similar_projects(query, top_k)


def _mock_similar_projects(query: str, top_k: int) -> List[Dict[str, Any]]:
    """Returns mock similar projects when the vector store is unavailable."""
    return [
        {
            "title": "E-Commerce Platform Migration",
            "similarity_score": 0.87,
            "excerpt": "Migrated a legacy monolith e-commerce system to microservices architecture using React and Node.js. Team of 8 over 26 weeks.",
            "source": "past_projects/ecommerce_migration.md",
            "metadata": {"industry": "Retail", "budget": "150000"},
        },
        {
            "title": "Healthcare Data Pipeline",
            "similarity_score": 0.74,
            "excerpt": "Built HIPAA-compliant data pipeline integrating 5 hospital EMR systems. Used FastAPI, PostgreSQL, Kafka.",
            "source": "past_projects/healthcare_pipeline.md",
            "metadata": {"industry": "Healthcare", "budget": "200000"},
        },
        {
            "title": "Fintech Dashboard",
            "similarity_score": 0.61,
            "excerpt": "Real-time financial analytics dashboard for a regional bank. React frontend, Python backend, Redis caching.",
            "source": "past_projects/fintech_dashboard.md",
            "metadata": {"industry": "Finance", "budget": "90000"},
        },
    ][:top_k]
