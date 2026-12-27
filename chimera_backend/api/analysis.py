"""
API Router for Corpus Analysis endpoints.
Handles cross-paper analysis, contradictions, claims explorer.
"""

from typing import List, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from chimera_backend.database.service import DatabaseService
from chimera_backend.corpus.service import CorpusService, Contradiction, ResearchGap

router = APIRouter(prefix="/projects/{project_id}", tags=["Analysis"])
db = DatabaseService()


class ClaimResponse(BaseModel):
    id: str
    paper_id: str
    claim_text: str
    claim_type: Optional[str] = None
    confidence: Optional[float] = None
    paper_title: Optional[str] = None


class ContradictionResponse(BaseModel):
    id: Optional[str] = None
    claim_a_text: str
    claim_b_text: str
    paper_a_title: Optional[str] = None
    paper_b_title: Optional[str] = None
    contradiction_type: str
    similarity_score: float
    explanation: str


class ResearchGapResponse(BaseModel):
    description: str
    related_claims: List[str]
    suggested_hypothesis: str
    priority: str


class AnalysisResponse(BaseModel):
    total_papers: int
    total_claims: int
    contradictions: List[ContradictionResponse]
    research_gaps: List[ResearchGapResponse]


@router.get("/claims", response_model=List[ClaimResponse])
async def get_project_claims(project_id: str):
    """Get all claims from all papers in a project."""
    claims = await db.get_project_claims(project_id)
    papers = await db.get_papers(project_id)
    paper_titles = {p.id: p.title or p.filename for p in papers}
    
    return [
        ClaimResponse(
            id=c.id,
            paper_id=c.paper_id,
            claim_text=c.claim_text,
            claim_type=c.claim_type,
            confidence=c.confidence,
            paper_title=paper_titles.get(c.paper_id)
        )
        for c in claims
    ]


@router.get("/contradictions", response_model=List[ContradictionResponse])
async def get_contradictions(project_id: str):
    """Get stored contradictions for a project."""
    contradictions = await db.get_contradictions(project_id)
    claims = await db.get_project_claims(project_id)
    papers = await db.get_papers(project_id)
    
    # Build lookup maps
    claim_texts = {c.id: c.claim_text for c in claims}
    claim_papers = {c.id: c.paper_id for c in claims}
    paper_titles = {p.id: p.title or p.filename for p in papers}
    
    return [
        ContradictionResponse(
            id=c.id,
            claim_a_text=claim_texts.get(c.claim_a_id, ""),
            claim_b_text=claim_texts.get(c.claim_b_id, ""),
            paper_a_title=paper_titles.get(claim_papers.get(c.claim_a_id)),
            paper_b_title=paper_titles.get(claim_papers.get(c.claim_b_id)),
            contradiction_type=c.contradiction_type or "UNKNOWN",
            similarity_score=c.similarity_score or 0.0,
            explanation=c.llm_explanation or ""
        )
        for c in contradictions
    ]


@router.post("/analyze", response_model=AnalysisResponse)
async def run_analysis(project_id: str):
    """
    Run full corpus analysis:
    - Detect contradictions
    - Identify research gaps
    """
    corpus = CorpusService()
    
    # Get basic counts
    papers = await db.get_papers(project_id)
    claims = await db.get_project_claims(project_id)
    
    completed_papers = [p for p in papers if p.status == "COMPLETED"]
    if len(completed_papers) < 2:
        raise HTTPException(
            status_code=400, 
            detail="Need at least 2 completed papers for cross-paper analysis"
        )
    
    # Detect contradictions
    contradictions = await corpus.detect_contradictions(project_id)
    
    # Identify research gaps
    gaps = await corpus.identify_research_gaps(project_id)
    
    # Build response
    paper_titles = {p.id: p.title or p.filename for p in papers}
    
    return AnalysisResponse(
        total_papers=len(completed_papers),
        total_claims=len(claims),
        contradictions=[
            ContradictionResponse(
                claim_a_text=c.claim_a_text,
                claim_b_text=c.claim_b_text,
                paper_a_title=c.paper_a_title,
                paper_b_title=c.paper_b_title,
                contradiction_type=c.contradiction_type,
                similarity_score=c.similarity_score,
                explanation=c.explanation
            )
            for c in contradictions
        ],
        research_gaps=[
            ResearchGapResponse(
                description=g.description,
                related_claims=g.related_claims,
                suggested_hypothesis=g.suggested_hypothesis,
                priority=g.priority
            )
            for g in gaps
        ]
    )


@router.get("/summary")
async def get_corpus_summary(project_id: str):
    """Get a summary of the corpus analysis."""
    corpus = CorpusService()
    return await corpus.generate_corpus_summary(project_id)
