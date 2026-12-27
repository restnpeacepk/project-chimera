from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any, Literal
from enum import Enum
import datetime

class VerificationStatus(str, Enum):
    VERIFIED = "VERIFIED"
    UNVERIFIABLE = "UNVERIFIABLE"
    CONTRADICTED = "CONTRADICTED"
    UNCERTAIN = "UNCERTAIN"

class Citation(BaseModel):
    source_paper_id: str
    page_number: int
    text_snippet: str
    figure_ref: Optional[str] = None
    
class Evidence(BaseModel):
    text: str
    citation: Citation
    confidence_score: float
    # New Context Fields
    sample_size: Optional[int] = None
    p_value: Optional[float] = None
    population: Optional[str] = None # e.g. "Mice", "Java Developers"
    experimental_conditions: Optional[str] = None # e.g. "Sleep deprived"

class Claim(BaseModel):
    id: str
    text: str
    category: str # e.g., "Hypothesis", "Method", "Result"
    evidence: List[Evidence]
    verification_status: VerificationStatus = VerificationStatus.UNCERTAIN
    fragility_score: float = 0.0
    # Higher order logic
    causal_direction: Optional[str] = None # "X causes Y", "Correlated", "Neutral"
    
class Variable(BaseModel):
    name: str
    description: str
    unit: Optional[str] = None

class ExperimentBlueprint(BaseModel):
    job_id: str
    title: str
    hypothesis: str
    variables: List[Variable]
    procedure_steps: List[str]
    statistical_test: str
    fragility_score: float
    causal_graph: Optional[Dict[str, Any]] = None # Nodes/Edges for frontend visualization
    priority: Optional[str] = "MEDIUM"  # HIGH, MEDIUM, LOW
    all_hypotheses: Optional[List[Dict[str, Any]]] = None  # All generated hypotheses
    generated_at: datetime.datetime = Field(default_factory=datetime.datetime.utcnow)
    
class ProcessingJob(BaseModel):
    job_id: str
    status: Literal["PENDING", "PROCESSING", "COMPLETED", "FAILED"]
    created_at: datetime.datetime
    updated_at: datetime.datetime
    result_path: Optional[str] = None
