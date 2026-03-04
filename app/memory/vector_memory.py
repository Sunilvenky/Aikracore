"""Vector Memory / RAG implementation using ChromaDB"""
import logging
import os
from typing import List, Dict, Any, Optional
import chromadb
from chromadb.utils import embedding_functions

logger = logging.getLogger(__name__)


from app.config import settings

class VectorMemory:
    """Vector database for semantic search and long-term memory (ChromaDB or Supabase)"""

    def __init__(self, persist_directory: str = "data/chromadb"):
        # Local Embedding Function
        self.embedding_fn = embedding_functions.DefaultEmbeddingFunction()
        
        # Check for Supabase
        if settings.supabase_url and settings.supabase_key:
            from supabase import create_client
            self.supabase = create_client(settings.supabase_url, settings.supabase_key)
            self.mode = "supabase"
            logger.info("VectorMemory initialized using Supabase pgvector")
        else:
            os.makedirs(persist_directory, exist_ok=True)
            self.client = chromadb.PersistentClient(path=persist_directory)
            self.collection = self.client.get_or_create_collection(
                name="memory",
                embedding_function=self.embedding_fn
            )
            self.mode = "chroma"
            logger.info(f"VectorMemory initialized at {persist_directory} (ChromaDB)")

    def save_memory(self, user_id: str, content: str, role: str, tenant_id: Optional[str] = None):
        """Save a piece of memory into the vector store"""
        if not content.strip():
            return
            
        import uuid
        doc_id = str(uuid.uuid4())
        
        if self.mode == "supabase":
            try:
                # Generate embedding
                embedding = self.embedding_fn([content])[0]
                payload = {
                    "id": doc_id,
                    "user_id": user_id,
                    "role": role,
                    "content": content,
                    "tenant_id": tenant_id or "default",
                    "embedding": embedding
                }
                self.supabase.table("vector_memory").insert(payload).execute()
                logger.debug(f"Saved vector memory to Supabase: {doc_id}")
            except Exception as e:
                logger.error(f"Error saving vector memory to Supabase: {e}")
        else:
            metadata = {
                "user_id": user_id,
                "role": role,
                "tenant_id": tenant_id or "default"
            }
            self.collection.add(
                documents=[content],
                metadatas=[metadata],
                ids=[doc_id]
            )
            logger.debug(f"Saved vector memory to Chroma: {doc_id}")

    def search_similar(self, query: str, user_id: str, tenant_id: Optional[str] = None, limit: int = 3) -> List[str]:
        """Search for semantically similar past memories"""
        try:
            if self.mode == "supabase":
                embedding = self.embedding_fn([query])[0]
                response = self.supabase.rpc(
                    "match_memories",
                    {
                        "query_embedding": embedding,
                        "match_user_id": user_id,
                        "match_tenant_id": tenant_id or "default",
                        "match_threshold": 0.3,
                        "match_count": limit
                    }
                ).execute()
                
                if response.data:
                    return [doc["content"] for doc in response.data]
                return []
            else:
                where_clause = {
                    "$and": [
                        {"user_id": {"$eq": user_id}}
                    ]
                }
                if tenant_id:
                    where_clause["$and"].append({"tenant_id": {"$eq": tenant_id}})
                    
                results = self.collection.query(
                    query_texts=[query],
                    n_results=limit,
                    where=where_clause
                )
                
                if results and results["documents"] and len(results["documents"]) > 0:
                    return results["documents"][0]
                return []
                
        except Exception as e:
            logger.error(f"Vector search error ({self.mode}): {e}")
            return []

# Singleton instance
vector_memory = VectorMemory()
