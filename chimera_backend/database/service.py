"""
Database Service for Multi-Paper Research Engine.
Uses Supabase (PostgreSQL) for persistent storage.
"""

import os
import json
from typing import List, Optional, Dict, Any
from datetime import datetime
from uuid import UUID
from pydantic import BaseModel
from supabase import create_client, Client


class ProjectModel(BaseModel):
    id: Optional[str] = None
    name: str
    description: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class PaperModel(BaseModel):
    id: Optional[str] = None
    project_id: str
    filename: str
    file_path: str
    title: Optional[str] = None
    authors: Optional[List[str]] = None
    doi: Optional[str] = None
    page_count: Optional[int] = None
    full_text: Optional[str] = None
    status: str = "PENDING"
    error_message: Optional[str] = None
    created_at: Optional[datetime] = None
    processed_at: Optional[datetime] = None


class ClaimModel(BaseModel):
    id: Optional[str] = None
    paper_id: str
    claim_text: str
    claim_type: Optional[str] = None
    exact_quote: Optional[str] = None
    page_number: Optional[int] = None
    confidence: Optional[float] = None
    p_value: Optional[float] = None
    sample_size: Optional[int] = None
    effect_size: Optional[float] = None
    embedding: Optional[List[float]] = None
    created_at: Optional[datetime] = None


class ContradictionModel(BaseModel):
    id: Optional[str] = None
    project_id: str
    claim_a_id: str
    claim_b_id: str
    similarity_score: Optional[float] = None
    contradiction_type: Optional[str] = None
    llm_explanation: Optional[str] = None
    created_at: Optional[datetime] = None


class DatabaseService:
    """
    Service for all database operations using Supabase.
    """
    
    def __init__(self):
        supabase_url = os.environ.get("SUPABASE_URL")
        supabase_key = os.environ.get("SUPABASE_KEY")
        
        if not supabase_url or not supabase_key:
            print("WARNING: Supabase credentials not found. Using mock mode.")
            self.client = None
        else:
            self.client: Client = create_client(supabase_url, supabase_key)
            print("DatabaseService: Connected to Supabase")
    
    # ========================================================================
    # PROJECT OPERATIONS
    # ========================================================================
    
    async def create_project(self, name: str, description: Optional[str] = None) -> ProjectModel:
        """Create a new project."""
        if not self.client:
            return ProjectModel(id="mock-project-id", name=name, description=description)
        
        data = {"name": name, "description": description}
        result = self.client.table("projects").insert(data).execute()
        return ProjectModel(**result.data[0])
    
    async def get_project(self, project_id: str) -> Optional[ProjectModel]:
        """Get a project by ID."""
        if not self.client:
            return None
        
        result = self.client.table("projects").select("*").eq("id", project_id).execute()
        if result.data:
            return ProjectModel(**result.data[0])
        return None
    
    async def list_projects(self) -> List[ProjectModel]:
        """List all projects."""
        if not self.client:
            return []
        
        result = self.client.table("projects").select("*").order("created_at", desc=True).execute()
        return [ProjectModel(**p) for p in result.data]
    
    async def delete_project(self, project_id: str) -> bool:
        """Delete a project and all its papers/claims (cascade)."""
        if not self.client:
            return True
        
        self.client.table("projects").delete().eq("id", project_id).execute()
        return True
    
    # ========================================================================
    # PAPER OPERATIONS
    # ========================================================================
    
    async def add_paper(
        self, 
        project_id: str, 
        filename: str, 
        file_path: str,
        title: Optional[str] = None
    ) -> PaperModel:
        """Add a paper to a project."""
        if not self.client:
            return PaperModel(id="mock-paper-id", project_id=project_id, filename=filename, file_path=file_path)
        
        data = {
            "project_id": project_id,
            "filename": filename,
            "file_path": file_path,
            "title": title,
            "status": "PENDING"
        }
        result = self.client.table("papers").insert(data).execute()
        return PaperModel(**result.data[0])
    
    async def get_paper(self, paper_id: str) -> Optional[PaperModel]:
        """Get a paper by ID."""
        if not self.client:
            return None
        
        result = self.client.table("papers").select("*").eq("id", paper_id).execute()
        if result.data:
            return PaperModel(**result.data[0])
        return None
    
    async def get_papers(self, project_id: str) -> List[PaperModel]:
        """Get all papers in a project."""
        if not self.client:
            return []
        
        result = self.client.table("papers").select("*").eq("project_id", project_id).order("created_at").execute()
        return [PaperModel(**p) for p in result.data]
    
    async def update_paper_status(
        self, 
        paper_id: str, 
        status: str, 
        error_message: Optional[str] = None,
        full_text: Optional[str] = None,
        title: Optional[str] = None,
        page_count: Optional[int] = None
    ) -> bool:
        """Update paper processing status."""
        if not self.client:
            return True
        
        data = {"status": status}
        if error_message:
            data["error_message"] = error_message
        if full_text:
            data["full_text"] = full_text
        if title:
            data["title"] = title
        if page_count:
            data["page_count"] = page_count
        if status == "COMPLETED":
            data["processed_at"] = datetime.utcnow().isoformat()
        
        self.client.table("papers").update(data).eq("id", paper_id).execute()
        return True
    
    async def delete_paper(self, paper_id: str) -> bool:
        """Delete a paper and its claims."""
        if not self.client:
            return True
        
        self.client.table("papers").delete().eq("id", paper_id).execute()
        return True
    
    # ========================================================================
    # CLAIM OPERATIONS
    # ========================================================================
    
    async def add_claims(self, paper_id: str, claims: List[Dict[str, Any]]) -> List[ClaimModel]:
        """Add multiple claims for a paper."""
        """Add multiple claims for a paper."""
        if not self.client or not claims:
            return []
        
        # Prepare claims data
        claims_data = []
        for c in claims:
            claim_record = {
                "paper_id": paper_id,
                "claim_text": c.get("claim", c.get("claim_text", "")),
                "claim_type": c.get("claim_type", "FINDING"),
                "exact_quote": c.get("exact_quote"),
                "page_number": c.get("page_number"),
                "confidence": c.get("confidence"),
                "p_value": c.get("p_value"),
                "sample_size": c.get("sample_size"),
                "effect_size": c.get("effect_size"),
            }
            # Handle embedding separately (pgvector format)
            if "embedding" in c and c["embedding"]:
                claim_record["embedding"] = c["embedding"]
            claims_data.append(claim_record)
        
        result = self.client.table("claims").insert(claims_data).execute()
        return [self._parse_claim_data(cl) for cl in result.data]
    
    async def get_claims(self, paper_id: str) -> List[ClaimModel]:
        """Get all claims for a paper."""
        if not self.client:
            return []
        
        result = self.client.table("claims").select("*").eq("paper_id", paper_id).execute()
        return [self._parse_claim_data(c) for c in result.data]
    
    async def get_project_claims(self, project_id: str) -> List[ClaimModel]:
        """Get all claims for all papers in a project."""
        if not self.client:
            return []
        
        # First get all paper IDs in the project
        papers = await self.get_papers(project_id)
        paper_ids = [p.id for p in papers]
        
        if not paper_ids:
            return []
        
        result = self.client.table("claims").select("*").in_("paper_id", paper_ids).execute()
        return [self._parse_claim_data(c) for c in result.data]

    def _parse_claim_data(self, data: Dict[str, Any]) -> ClaimModel:
        """Helper to parse claim data from DB, specifically handling string vectors."""
        if "embedding" in data and isinstance(data["embedding"], str):
            try:
                data["embedding"] = json.loads(data["embedding"])
            except:
                data["embedding"] = None
        return ClaimModel(**data)
    
    async def update_claim_embedding(self, claim_id: str, embedding: List[float]) -> bool:
        """Update the embedding for a claim."""
        if not self.client:
            return True
        self.client.table("claims").update({"embedding": embedding}).eq("id", claim_id).execute()
        return True
    
    async def search_similar_claims(
        self, 
        embedding: List[float], 
        project_id: str,
        threshold: float = 0.85,
        limit: int = 10
    ) -> List[Dict[str, Any]]:
        """Search for similar claims using vector similarity."""
        if not self.client:
            return []
        
        # Use Supabase RPC for vector similarity search
        # Requires a function to be created in Supabase
        result = self.client.rpc(
            "match_claims",
            {
                "query_embedding": embedding,
                "project_id": project_id,
                "match_threshold": threshold,
                "match_count": limit
            }
        ).execute()
        
        return result.data if result.data else []
    
    # ========================================================================
    # CONTRADICTION OPERATIONS
    # ========================================================================
    
    async def add_contradiction(
        self,
        project_id: str,
        claim_a_id: str,
        claim_b_id: str,
        similarity_score: float,
        contradiction_type: str,
        llm_explanation: str
    ) -> ContradictionModel:
        """Add a detected contradiction."""
        if not self.client:
            return ContradictionModel(
                id="mock-contradiction-id",
                project_id=project_id,
                claim_a_id=claim_a_id,
                claim_b_id=claim_b_id
            )
        
        data = {
            "project_id": project_id,
            "claim_a_id": claim_a_id,
            "claim_b_id": claim_b_id,
            "similarity_score": similarity_score,
            "contradiction_type": contradiction_type,
            "llm_explanation": llm_explanation
        }
        result = self.client.table("contradictions").insert(data).execute()
        return ContradictionModel(**result.data[0])
    
    async def get_contradictions(self, project_id: str) -> List[ContradictionModel]:
        """Get all contradictions in a project."""
        if not self.client:
            return []
        
        result = self.client.table("contradictions").select("*").eq("project_id", project_id).execute()
        return [ContradictionModel(**c) for c in result.data]
    
    # ========================================================================
    # FILE STORAGE OPERATIONS
    # ========================================================================
    
    async def upload_file(self, bucket: str, file_path: str, file_content: bytes, content_type: str = "application/octet-stream") -> str:
        """Upload a file to Supabase Storage."""
        if not self.client:
            return f"mock://{file_path}"
        
        result = self.client.storage.from_(bucket).upload(
            file_path, 
            file_content, 
            file_options={"content-type": content_type}
        )
        return result.path if hasattr(result, 'path') else file_path
    
    async def get_file_url(self, bucket: str, file_path: str) -> str:
        """Get public URL for a stored file."""
        if not self.client:
            return f"mock://{file_path}"
        
        result = self.client.storage.from_(bucket).get_public_url(file_path)
        return result

    async def get_signed_url(self, bucket: str, file_path: str, expiry: int = 3600) -> str:
        """Get signed URL for a stored file."""
        if not self.client:
            return f"mock://{file_path}"
        
        # create_signed_url returns a dict like {'signedURL': '...'} or just header?
        # Actually it returns a dict.
        try:
            result = self.client.storage.from_(bucket).create_signed_url(file_path, expiry)
            # Depending on version it might be a dict or object
            if isinstance(result, dict):
                return result.get("signedURL", "")
            return result
        except Exception as e:
            print(f"Error getting signed URL: {e}")
            # Fallback to public URL if signing fails
            return await self.get_file_url(bucket, file_path)
