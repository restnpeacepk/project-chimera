"""
Corpus Service for Cross-Paper Analysis.
Handles semantic claim matching, contradiction detection, and gap analysis.
"""

import os
import json
import time
from typing import List, Dict, Any, Optional, Tuple
from pydantic import BaseModel

from chimera_backend.database.service import DatabaseService, ClaimModel
from chimera_backend.common.llm_provider import LLMFactory


class ClaimPair(BaseModel):
    """A pair of potentially related claims from different papers."""
    claim_a: Dict[str, Any]
    claim_b: Dict[str, Any]
    similarity_score: float
    paper_a_title: Optional[str] = None
    paper_b_title: Optional[str] = None


class Contradiction(BaseModel):
    """A detected contradiction between two claims."""
    claim_a_id: str
    claim_b_id: str
    claim_a_text: str
    claim_b_text: str
    paper_a_title: Optional[str] = None
    paper_b_title: Optional[str] = None
    contradiction_type: str  # DIRECT, PARTIAL, METHODOLOGICAL
    similarity_score: float
    explanation: str


class ResearchGap(BaseModel):
    """An identified gap in the research."""
    description: str
    related_claims: List[str]
    suggested_hypothesis: str
    priority: str  # HIGH, MEDIUM, LOW


class CorpusService:
    """
    Service for cross-paper corpus analysis.
    """
    
    def __init__(self):
        self.db = DatabaseService()
        self.model = LLMFactory.get_model("gemini-3-pro-preview")
        print("CorpusService: Initialized with Gemini 3.0 Pro")
    
    async def find_similar_claims(
        self, 
        project_id: str, 
        threshold: float = 0.87
    ) -> List[ClaimPair]:
        """
        Find semantically similar claims across papers in a project.
        Uses cosine similarity on embeddings.
        """
        print(f"Finding similar claims in project {project_id}...")
        
        # Get all claims from the project
        claims = await self.db.get_project_claims(project_id)
        
        if len(claims) < 2:
            print("Not enough claims for comparison")
            return []
        
        # 1. Backfill Embeddings if missing
        print("Checking for missing embeddings...")
        claims_with_embeddings = []
        for c in claims:
            if not c.embedding:
                print(f"Generating embedding for claim {c.id[:8]}...")
                try:
                    vec = self.model.embed_content(c.claim_text)
                    if vec:
                        c.embedding = vec
                        await self.db.update_claim_embedding(c.id, vec)
                        claims_with_embeddings.append(c)
                except Exception as e:
                    print(f"Failed to embed claim {c.id}: {e}")
            else:
                claims_with_embeddings.append(c)
        
        claims = claims_with_embeddings
        print(f"Proceeding with {len(claims)} claims with embeddings")
        
        # Get paper info for context
        papers = await self.db.get_papers(project_id)
        paper_titles = {p.id: p.title or p.filename for p in papers}
        
        # 2. Compute Cosine Similarity Matrix
        similar_pairs = []
        
        def cosine_sim(v1, v2):
             if not v1 or not v2: return 0.0
             dot = sum(a*b for a, b in zip(v1, v2))
             norm_a = sum(a*a for a in v1) ** 0.5
             norm_b = sum(b*b for b in v2) ** 0.5
             return dot / (norm_a * norm_b) if norm_a > 0 and norm_b > 0 else 0.0

        for i, claim_a in enumerate(claims):
            for claim_b in claims[i+1:]:
                # Skip if same paper
                if claim_a.paper_id == claim_b.paper_id:
                    continue
                
                sim = cosine_sim(claim_a.embedding, claim_b.embedding)
                
                if sim >= threshold:
                    similar_pairs.append(ClaimPair(
                        claim_a={
                            "id": claim_a.id,
                            "text": claim_a.claim_text,
                            "paper_id": claim_a.paper_id
                        },
                        claim_b={
                            "id": claim_b.id,
                            "text": claim_b.claim_text,
                            "paper_id": claim_b.paper_id
                        },
                        similarity_score=sim,
                        paper_a_title=paper_titles.get(claim_a.paper_id),
                        paper_b_title=paper_titles.get(claim_b.paper_id)
                    ))
        
        print(f"Found {len(similar_pairs)} similar claim pairs")
        
        if not similar_pairs:
            print("No similar claims found to check for contradictions")
            return []
        
        contradictions = []
        
        for pair in similar_pairs:
            # Rate limiting sleep
            time.sleep(1.0)
            
            prompt = f"""
            Analyze these two scientific claims for potential contradictions.
            
            Claim A (from {pair.paper_a_title or 'Paper A'}): "{pair.claim_a['text']}"
            
            Claim B (from {pair.paper_b_title or 'Paper B'}): "{pair.claim_b['text']}"
            
            Task:
            1. Are these claims talking about the same specific relationship/effect?
            2. If yes, do their findings contradict? (e.g. one says positive effect, other says negative or null)
            
            Return JSON in this format:
            {{
                "is_contradiction": boolean,
                "contradiction_type": "DIRECT" | "Nuance" | "None",
                "explanation": "Brief explanation of the conflict or why there is none"
            }}
            """
            
            try:
                response = self.model.generate_content(prompt, generation_config={"response_mime_type": "application/json"})
                result = json.loads(response.text)
                
                if result["is_contradiction"]:
                    contradiction = Contradiction(
                        claim_a_id=pair.claim_a["id"],
                        claim_b_id=pair.claim_b["id"],
                        similarity_score=pair.similarity_score,
                        contradiction_type=result["contradiction_type"],
                        explanation=result["explanation"],
                        claim_a_text=pair.claim_a["text"],
                        claim_b_text=pair.claim_b["text"],
                        paper_a_title=pair.paper_a_title,
                        paper_b_title=pair.paper_b_title
                    )
                    contradictions.append(contradiction)
                    
                    # Store in DB
                    await self.db.add_contradiction(
                        project_id=project_id,
                        claim_a_id=pair.claim_a["id"],
                        claim_b_id=pair.claim_b["id"],
                        similarity_score=pair.similarity_score,
                        contradiction_type=result["contradiction_type"],
                        llm_explanation=result["explanation"]
                    )
            except Exception as e:
                print(f"Error checking contradiction: {e}")
                if "429" in str(e):
                    print("Rate limit exceeded. Waiting 5s...")
                    time.sleep(5.0)
                continue
        
        print(f"Found {len(contradictions)} contradictions")
        return contradictions
    
    async def _check_contradiction(
        self, 
        claim_a: str, 
        claim_b: str
    ) -> Dict[str, Any]:
        """
        Check if two claims contradict each other using LLM.
        """
        prompt = f"""
        Analyze if these two scientific claims contradict each other.
        
        Claim A: "{claim_a}"
        
        Claim B: "{claim_b}"
        
        Types of contradictions:
        - DIRECT: Claims make opposite statements about the same thing
        - PARTIAL: Claims have some conflicting aspects but also agreements
        - METHODOLOGICAL: Claims differ due to different methods/contexts
        
        If they do NOT contradict, return:
        {{"is_contradiction": false}}
        
        If they DO contradict, return:
        {{
            "is_contradiction": true,
            "type": "DIRECT" | "PARTIAL" | "METHODOLOGICAL",
            "explanation": "Brief explanation of the contradiction"
        }}
        
        Return ONLY valid JSON.
        """
        
        try:
            response = self.model.generate_content(
                prompt,
                generation_config={"response_mime_type": "application/json"}
            )
            result = json.loads(response.text)
            
            if not result.get("is_contradiction"):
                return {"is_contradiction": False}
            
            return {
                "is_contradiction": True,
                "type": result.get("type", "PARTIAL"),
                "explanation": result.get("explanation", "Claims appear to contradict.")
            }
        except Exception as e:
            print(f"Contradiction check error: {e}")
            return {"is_contradiction": False}
    
    async def identify_research_gaps(
        self, 
        project_id: str
    ) -> List[ResearchGap]:
        """
        Identify research gaps based on the corpus of claims.
        """
        print(f"Identifying research gaps in project {project_id}...")
        
        # Get all claims
        claims = await self.db.get_project_claims(project_id)
        
        if len(claims) < 3:
            print("Not enough claims for gap analysis")
            return []
        
        # Prepare claims text for LLM
        claims_text = "\n".join([
            f"- {c.claim_text}" for c in claims[:50]  # Limit to 50 claims
        ])
        
        prompt = f"""
        Analyze these scientific claims from multiple research papers and identify research gaps.
        
        Claims:
        {claims_text}
        
        Identify 3-5 research gaps - areas that have NOT been adequately explored based on these claims.
        
        For each gap, provide:
        1. A description of the gap
        2. Which claims relate to this gap
        3. A suggested hypothesis to address the gap
        4. Priority (HIGH/MEDIUM/LOW)
        
        Return as JSON array:
        [
            {{
                "description": "Description of the research gap",
                "related_claims": ["claim text 1", "claim text 2"],
                "suggested_hypothesis": "A testable hypothesis",
                "priority": "HIGH"
            }}
        ]
        """
        
        try:
            response = self.model.generate_content(
                prompt,
                generation_config={"response_mime_type": "application/json"}
            )
            gaps_data = json.loads(response.text)
            
            gaps = []
            for g in gaps_data:
                gaps.append(ResearchGap(
                    description=g.get("description", ""),
                    related_claims=g.get("related_claims", []),
                    suggested_hypothesis=g.get("suggested_hypothesis", ""),
                    priority=g.get("priority", "MEDIUM")
                ))
            
            print(f"Identified {len(gaps)} research gaps")
            return gaps
            
        except Exception as e:
            print(f"Gap analysis error: {e}")
            return []
    
    async def generate_corpus_summary(
        self, 
        project_id: str
    ) -> Dict[str, Any]:
        """
        Generate a comprehensive summary of the corpus analysis.
        """
        claims = await self.db.get_project_claims(project_id)
        papers = await self.db.get_papers(project_id)
        contradictions = await self.db.get_contradictions(project_id)
        
        summary = {
            "total_papers": len(papers),
            "total_claims": len(claims),
            "contradictions_found": len(contradictions),
            "papers": [
                {
                    "title": p.title or p.filename,
                    "status": p.status,
                    "claims_count": len([c for c in claims if c.paper_id == p.id])
                }
                for p in papers
            ],
            "top_contradictions": [
                {
                    "claim_a": c.claim_a_id,
                    "claim_b": c.claim_b_id,
                    "type": c.contradiction_type,
                    "explanation": c.llm_explanation
                }
                for c in contradictions[:5]
            ]
        }
        
        return summary
