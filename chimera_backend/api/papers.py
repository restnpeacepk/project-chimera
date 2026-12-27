"""
API Router for Paper endpoints.
Handles paper upload, listing, and management within projects.
"""

import os
import uuid
from typing import List, Optional
from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from pydantic import BaseModel

from chimera_backend.database.service import DatabaseService, PaperModel

router = APIRouter(prefix="/projects/{project_id}/papers", tags=["Papers"])
db = DatabaseService()


class PaperResponse(BaseModel):
    id: str
    project_id: str
    filename: str
    title: Optional[str] = None
    status: str
    page_count: Optional[int] = None
    error_message: Optional[str] = None
    created_at: Optional[str] = None
    processed_at: Optional[str] = None


class PaperListResponse(BaseModel):
    papers: List[PaperResponse]
    total: int
    pending: int
    completed: int
    failed: int


@router.post("", response_model=List[PaperResponse])
async def upload_papers(
    project_id: str,
    files: List[UploadFile] = File(...)
):
    """
    Upload multiple PDF papers to a project.
    Papers are stored and queued for processing.
    """
    # Verify project exists
    project = await db.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    uploaded_papers = []
    
    for file in files:
        if not file.filename.lower().endswith('.pdf'):
            continue  # Skip non-PDF files
        
        # Generate unique file path
        file_id = str(uuid.uuid4())
        file_path = f"projects/{project_id}/{file_id}_{file.filename}"
        
        # Read file content
        content = await file.read()
        
        # Upload to Supabase Storage
        # Upload to Supabase Storage
        try:
            storage_path = await db.upload_file("papers", file_path, content, content_type="application/pdf")
        except Exception as e:
            print(f"Storage upload failed: {e}")
            raise HTTPException(status_code=500, detail=f"Storage upload failed: {str(e)}")
        
        # Create paper record in database
        paper = await db.add_paper(
            project_id=project_id,
            filename=file.filename,
            file_path=storage_path,
            title=file.filename.replace('.pdf', '').replace('_', ' ')
        )
        
        uploaded_papers.append(PaperResponse(
            id=paper.id,
            project_id=paper.project_id,
            filename=paper.filename,
            title=paper.title,
            status=paper.status,
            created_at=str(paper.created_at) if paper.created_at else None
        ))
    
    return uploaded_papers


@router.get("", response_model=PaperListResponse)
async def list_papers(project_id: str):
    """List all papers in a project with status summary."""
    papers = await db.get_papers(project_id)
    
    paper_responses = [
        PaperResponse(
            id=p.id,
            project_id=p.project_id,
            filename=p.filename,
            title=p.title,
            status=p.status,
            page_count=p.page_count,
            error_message=p.error_message,
            created_at=str(p.created_at) if p.created_at else None,
            processed_at=str(p.processed_at) if p.processed_at else None
        )
        for p in papers
    ]
    
    return PaperListResponse(
        papers=paper_responses,
        total=len(papers),
        pending=len([p for p in papers if p.status == "PENDING"]),
        completed=len([p for p in papers if p.status == "COMPLETED"]),
        failed=len([p for p in papers if p.status == "FAILED"])
    )


@router.get("/{paper_id}", response_model=PaperResponse)
async def get_paper(project_id: str, paper_id: str):
    """Get a specific paper."""
    paper = await db.get_paper(paper_id)
    if not paper or paper.project_id != project_id:
        raise HTTPException(status_code=404, detail="Paper not found")
    
    return PaperResponse(
        id=paper.id,
        project_id=paper.project_id,
        filename=paper.filename,
        title=paper.title,
        status=paper.status,
        page_count=paper.page_count,
        error_message=paper.error_message,
        created_at=str(paper.created_at) if paper.created_at else None,
        processed_at=str(paper.processed_at) if paper.processed_at else None
    )


@router.delete("/{paper_id}")
async def delete_paper(project_id: str, paper_id: str):
    """Delete a specific paper and its claims."""
    paper = await db.get_paper(paper_id)
    if not paper or paper.project_id != project_id:
        raise HTTPException(status_code=404, detail="Paper not found")
    
    await db.delete_paper(paper_id)
    return {"status": "deleted", "paper_id": paper_id}


@router.post("/{paper_id}/retry")
async def retry_paper(project_id: str, paper_id: str):
    """Retry processing a failed paper."""
    paper = await db.get_paper(paper_id)
    if not paper or paper.project_id != project_id:
        raise HTTPException(status_code=404, detail="Paper not found")
    
    if paper.status != "FAILED":
        raise HTTPException(status_code=400, detail="Paper is not in FAILED state")
    
    # Reset status to PENDING for re-processing
    await db.update_paper_status(paper_id, "PENDING", error_message=None)
    
    return {"status": "retry_queued", "paper_id": paper_id}
