"""
API Router for Ingestion endpoints.
Handles paper ingestion (parsing, claim extraction, embedding).
"""

import asyncio
import json
from typing import List, Optional
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from chimera_backend.database.service import DatabaseService
from chimera_backend.ingestion.service import IngestionService
from chimera_backend.reasoning.service import ReasoningService

router = APIRouter(prefix="/projects/{project_id}", tags=["Ingestion"])
db = DatabaseService()


class IngestionStatus(BaseModel):
    total: int
    completed: int
    processing: int
    failed: int
    papers: List[dict]


@router.post("/ingest")
async def start_ingestion(project_id: str):
    """
    Start ingestion for all PENDING papers in the project.
    Returns SSE stream with real-time progress.
    """
    # Verify project exists
    project = await db.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    papers = await db.get_papers(project_id)
    pending_papers = [p for p in papers if p.status == "PENDING"]
    
    if not pending_papers:
        raise HTTPException(status_code=400, detail="No pending papers to ingest")
    
    async def ingestion_stream():
        """SSE stream for ingestion progress."""
        ingestor = IngestionService()
        reasoner = ReasoningService()
        
        total = len(pending_papers)
        completed = 0
        failed = 0
        
        # Send initial status
        yield f"data: {json.dumps({'type': 'status', 'total': total, 'completed': 0, 'failed': 0})}\n\n"
        
        # Process papers with limited concurrency
        MAX_CONCURRENT = 3
        semaphore = asyncio.Semaphore(MAX_CONCURRENT)
        
        async def process_paper(paper):
            nonlocal completed, failed
            
            async with semaphore:
                paper_id = paper.id
                filename = paper.filename
                
                try:
                    # Update status to PROCESSING
                    await db.update_paper_status(paper_id, "PROCESSING")
                    yield f"data: {json.dumps({'type': 'log', 'paper_id': paper_id, 'message': f'Processing {filename}...'})}\n\n"
                    
                    # Get file from storage (use signed URL for safety)
                    file_url = await db.get_signed_url("papers", paper.file_path)
                    
                    # Download file content
                    import requests
                    import tempfile
                    import os
                    
                    # For Supabase storage URLs
                    if file_url.startswith("http"):
                        response = requests.get(file_url)
                        if response.status_code != 200:
                            raise Exception(f"Failed to download file: Status {response.status_code}, Response: {response.text[:200]}")
                        content = response.content
                        if len(content) < 100:
                            print(f"[WARNING] Downloaded file content too small: {len(content)} bytes")
                    else:
                        # Fallback: file might be local
                        with open(paper.file_path, "rb") as f:
                            content = f.read()
                    
                    # Save to temp file
                    temp_dir = os.environ.get("TEMP_DIR", "/tmp")
                    temp_path = os.path.join(temp_dir, f"{paper_id}.pdf")
                    with open(temp_path, "wb") as f:
                        f.write(content)
                    
                    # Parse PDF
                    yield f"data: {json.dumps({'type': 'log', 'paper_id': paper_id, 'message': f'Parsing PDF...'})}\n\n"
                    chunks = await ingestor.parse_pdf(temp_path)
                    full_text = "\n\n".join([c["text"] for c in chunks])
                    page_count = len(chunks)
                    
                    # Extract claims
                    yield f"data: {json.dumps({'type': 'log', 'paper_id': paper_id, 'message': f'Extracting claims...'})}\n\n"
                    claims = await reasoner.extract_claims(full_text)
                    
                    # Prepare claims for database
                    claims_data = []
                    for claim in claims:
                        claim_dict = {
                            "claim_text": claim.text,
                            "claim_type": "FINDING",
                            "confidence": getattr(claim, 'confidence', None),
                        }
                        # Add evidence details if available
                        if hasattr(claim, 'evidence') and claim.evidence:
                            evidence = claim.evidence
                            claim_dict["p_value"] = getattr(evidence, 'p_value', None)
                            claim_dict["sample_size"] = getattr(evidence, 'sample_size', None)
                            claim_dict["effect_size"] = getattr(evidence, 'effect_size', None)
                        claims_data.append(claim_dict)
                    
                    # Store claims in database
                    await db.add_claims(paper_id, claims_data)
                    
                    # Update paper status to COMPLETED
                    await db.update_paper_status(
                        paper_id, 
                        "COMPLETED",
                        full_text=full_text[:10000],  # Store first 10k chars
                        page_count=page_count
                    )
                    
                    completed += 1
                    yield f"data: {json.dumps({'type': 'paper_complete', 'paper_id': paper_id, 'claims_count': len(claims_data)})}\n\n"
                    
                    # Cleanup temp file
                    os.remove(temp_path)
                    
                except Exception as e:
                    import traceback
                    traceback.print_exc()
                    await db.update_paper_status(paper_id, "FAILED", error_message=str(e))
                    failed += 1
                    yield f"data: {json.dumps({'type': 'paper_failed', 'paper_id': paper_id, 'error': str(e)})}\n\n"
        
        # Process all papers
        for paper in pending_papers:
            async for event in process_paper(paper):
                yield event
            
            # Send progress update
            yield f"data: {json.dumps({'type': 'status', 'total': total, 'completed': completed, 'failed': failed})}\n\n"
        
        # Final status
        yield f"data: {json.dumps({'type': 'complete', 'total': total, 'completed': completed, 'failed': failed})}\n\n"
    
    return StreamingResponse(
        ingestion_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive"
        }
    )


@router.get("/ingest/status")
async def get_ingestion_status(project_id: str):
    """Get current ingestion status for a project."""
    papers = await db.get_papers(project_id)
    
    status = {
        "total": len(papers),
        "completed": len([p for p in papers if p.status == "COMPLETED"]),
        "processing": len([p for p in papers if p.status == "PROCESSING"]),
        "pending": len([p for p in papers if p.status == "PENDING"]),
        "failed": len([p for p in papers if p.status == "FAILED"]),
        "papers": [
            {
                "id": p.id,
                "filename": p.filename,
                "status": p.status,
                "error": p.error_message
            }
            for p in papers
        ]
    }
    
    return status
