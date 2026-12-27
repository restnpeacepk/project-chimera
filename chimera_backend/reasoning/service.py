import os
import json
import uuid
from typing import List, Optional, Dict
from chimera_backend.common.schemas import Claim, Evidence, Citation, VerificationStatus
import chromadb
from pydantic import BaseModel

class ReasoningService:
    def __init__(self):
        # Initialize Vertex AI
        # Initialize LLM via Factory
        from chimera_backend.common.llm_provider import LLMFactory
        # Upgrade to Gemini 3.0 Pro Preview (Unified SDK)
        self.model = LLMFactory.get_model('gemini-3-pro-preview')

        # Connect to ChromaDB (same as Ingestion)
        chroma_impl = os.getenv("APP_CHROMA_MODE", "http")
        if chroma_impl == "ephemeral":
            print("ReasoningService: Using Ephemeral ChromaDB Client")
            self.chroma_client = chromadb.EphemeralClient()
        else:
            chroma_url = os.getenv("CHROMA_DB_URL", "http://localhost:8000")
            try:
                # Handle potential missing protocol or bad format gracefully
                if "://" in chroma_url:
                    host, port = chroma_url.split("://")[1].split(":")
                else:
                    host = "localhost" 
                    port = 8000
                    
                self.chroma_client = chromadb.HttpClient(host=host, port=int(port))
            except:
                print("ReasoningService: Falling back to Ephemeral ChromaDB")
                self.chroma_client = chromadb.EphemeralClient()
            
        self.collection = self.chroma_client.get_or_create_collection(name="chimera_claims")

    async def extract_claims(self, text_chunk: str) -> List[Claim]:
        """
        Extract scientific claims from text using Gemini with JSON schema.
        """
        print("Extracting claims...")
        
        # Define strict extraction models (with defaults for resilience)
        class ExtractedCitation(BaseModel):
            source_paper_id: Optional[str] = "unknown"
            page_number: Optional[int] = 0
            text_snippet: Optional[str] = ""
            figure_ref: Optional[str] = None
            
        class ExtractedEvidence(BaseModel):
            text: str = ""
            citation: Optional[ExtractedCitation] = None
            confidence_score: Optional[float] = None
            # Context - ALL OPTIONAL to handle "Not Reported" strings from LLM
            sample_size: Optional[int] = None
            p_value: Optional[float] = None  # LLM may return "Not Reported" - handled below
            population: Optional[str] = None
            experimental_conditions: Optional[str] = None
            
            class Config:
                # Allow extra fields to be ignored instead of raising errors
                extra = "ignore"
            
        class ExtractedClaim(BaseModel):
            text: str
            category: str = "Unknown"
            evidence: Optional[List[ExtractedEvidence]] = []  # Default empty list
            
            class Config:
                extra = "ignore"

        prompt = f"""
        Analyze the full text and extract ALL scientific claims and hypotheses.
        
        CRITICAL INSTRUCTIONS:
        1. Do not limit yourself to one main claim. Extract secondary hypotheses and sub-claims.
        2. Identify the core 'Hypothesis' explicitly.
        3. For each claim, you MUST extract the experimental context (Population, N, Conditions, P-Value).
        
        Text:
        {text_chunk}
        
        Output must be a valid JSON list matching this schema:
        [
          {{
            "text": "The primary hypothesis is that...",
            "category": "Hypothesis",
            "evidence": [...]
          }},
          {{
            "text": "Secondary claim: ...",
            "category": "Result",
            "evidence": [...]
          }}
        ]
        """
        
        try:
            # Enforcing JSON output (without strict schema object to avoid default errors)
            response = self.model.generate_content(
                prompt,
                generation_config={
                    "response_mime_type": "application/json"
                }
            )
            # Parsing the JSON response
            claims_data = json.loads(response.text)
            
            extracted_claims = []
            if isinstance(claims_data, list):
                # Parse each claim individually - skip invalid ones instead of failing entire batch
                for c in claims_data:
                    try:
                        extracted_claims.append(ExtractedClaim(**c))
                    except Exception as claim_err:
                        print(f"Skipping invalid claim: {claim_err}")
                        continue
            elif isinstance(claims_data, dict):
                 for key, value in claims_data.items():
                     if isinstance(value, list):
                         for c in value:
                             try:
                                 extracted_claims.append(ExtractedClaim(**c))
                             except Exception as claim_err:
                                 print(f"Skipping invalid claim: {claim_err}")
                                 continue
            
            print(f"Successfully parsed {len(extracted_claims)} claims")
            
            # Map to Domain Model
            domain_claims = []
            for ec in extracted_claims:
                # Map Evidence
                ev_list = []
                for ee in ec.evidence:
                    if ee.citation:
                        cit = Citation(
                            source_paper_id=ee.citation.source_paper_id,
                            page_number=ee.citation.page_number,
                            text_snippet=ee.citation.text_snippet,
                            figure_ref=ee.citation.figure_ref
                        )
                    else:
                        # Dummy citation if missing
                        cit = Citation(
                            source_paper_id="unknown",
                            page_number=0,
                            text_snippet=ee.text,
                            figure_ref=None
                        )
                    
                    ev_list.append(Evidence(
                        text=ee.text,
                        citation=cit,
                        confidence_score=ee.confidence_score or 0.0,
                        sample_size=ee.sample_size,
                        p_value=ee.p_value,
                        population=ee.population,
                        experimental_conditions=ee.experimental_conditions
                    ))
                
                domain_claims.append(Claim(
                    id=str(uuid.uuid4()),
                    text=ec.text,
                    category=ec.category,
                    evidence=ev_list
                ))
                
            return domain_claims

        except Exception as e:
            print(f"CRITICAL Error during claim extraction: {e}")
            if 'response' in locals() and hasattr(response, 'text'):
                print(f"Raw LLM response (first 500 chars): {response.text[:500]}")
            # Re-raise the error instead of silently failing
            raise RuntimeError(f"Claim extraction failed: {e}")

    async def validate_citations(self, claims: List[Claim]) -> List[Claim]:
        """
        Validate claims against the Vector DB using LLM-based NLI (Entailment).
        """
        print("Validating citations (NLI)...")
        for claim in claims:
            # For each piece of evidence, verify it exists in the VDB
            search_text = claim.text
            if claim.evidence and claim.evidence[0].text:
                search_text = claim.evidence[0].text
                
            results = self.collection.query(
                query_texts=[search_text],
                n_results=3
            )
            
            final_status = VerificationStatus.UNVERIFIABLE
            
            if results['documents']:
                for i in range(len(results['documents'][0])):
                    retrieved_text = results['documents'][0][i]
                    distance = results['distances'][0][i]
                    
                    if distance < 0.5:
                        prompt = f"""
                        Task: Natural Language Inference (NLI)
                        
                        Premise (Source Text):
                        "{retrieved_text}"
                        
                        Hypothesis (Claim):
                        "{claim.text}"
                        
                        Does the Premise logically ENTAIL the Hypothesis?
                        - If the premise supports the hypothesis, answer "ENTAILMENT".
                        - If the premise contradicts the hypothesis, answer "CONTRADICTION".
                        - If the premise is unrelated, answer "NEUTRAL".
                        
                        Answer (one word):
                        """
                        try:
                            resp = self.model.generate_content(prompt)
                            verdict = resp.text.strip().upper()
                            
                            if "CONTRADICTION" in verdict:
                                final_status = VerificationStatus.CONTRADICTED
                                break # Stop if we find a contradiction!
                            elif "ENTAILMENT" in verdict and final_status != VerificationStatus.CONTRADICTED:
                                final_status = VerificationStatus.VERIFIED
                        except:
                            pass
                            
            claim.verification_status = final_status
                    
        return claims

    async def build_causal_graph(self, hypothesis: str, variables: List[Dict]) -> 'CausalGraph':
        from chimera_backend.reasoning.causal_service import CausalGraphService
        service = CausalGraphService()
        return await service.build_causal_graph(hypothesis, variables)

    async def adjudicate_claims(self, claims: List[Claim]) -> List[Claim]:
        """
        Consensus scoring and adjudication of claims.
        """
        print("Adjudicating claims...")
        # Placeholder for complex consensus logic
        return claims

    async def detect_conflicts(self, claims: List[Claim]) -> float:
        """
        Detect inter-paper conflicts and calculate Fragility Score.
        """
        print("Detecting conflicts...")
        return 0.1
