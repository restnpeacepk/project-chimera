import os
import json
from enum import Enum
from typing import List, Optional, Dict
from pydantic import BaseModel
import vertexai
from vertexai.generative_models import GenerativeModel

class VariableType(str, Enum):
    TREATMENT = "TREATMENT"
    OUTCOME = "OUTCOME"
    CONFOUNDER = "CONFOUNDER" # Affects both Treatment and Outcome
    COLLIDER = "COLLIDER"     # Affected by both Treatment and Outcome
    MEDIATOR = "MEDIATOR"     # Treatment -> Mediator -> Outcome
    COVARIATE = "COVARIATE"   # Other variables
    UNMEASURED_CONFOUNDER = "UNMEASURED_CONFOUNDER" # Variables hypothesized but not measuring

class CausalNode(BaseModel):
    name: str
    variable_type: VariableType
    description: str

class CausalEdge(BaseModel):
    source: str
    target: str
    description: str # e.g. "increases risk of"

class CausalGraph(BaseModel):
    nodes: List[CausalNode]
    edges: List[CausalEdge]
    identified_confounders: List[str]
    validity_assessment: str # "VALID", "INVALID_DUE_TO_CONFOUNDER", "UNCERTAIN"

class CausalGraphService:
    def __init__(self):
        from chimera_backend.common.llm_provider import LLMFactory
        self.model = LLMFactory.get_model("gemini-3-pro-preview")

    async def build_causal_graph(self, hypothesis: str, variables: List[Dict]) -> CausalGraph:
        """
        Construct a Causal DAG from the hypothesis and variables.
        """
        print("Constructing Causal Graph...")
        
        # Prepare context (Variables list)
        vars_desc = "\n".join([f"- {v['name']}: {v['description']}" for v in variables])
        
        prompt = f"""
        Task: Construct a Causal Directed Acyclic Graph (DAG) for the following experimental hypothesis.
        
        Hypothesis: "{hypothesis}"
        
        Variables:
        {vars_desc}
        
        Steps:
        1. Identify the TREATMENT (Independent Variable) and OUTCOME (Dependent Variable).
        2. Analyze other variables:
           - Is it a CONFOUNDER? (Does it cause BOTH treatment and outcome? e.g. Age, SES)
           - Is it a MEDIATOR? (Does Treatment cause it, and it causes Outcome?)
           - Is it a COLLIDER? (Do both Treatment and Outcome cause it?)
        3. Identify any unmeasured confounders that MIGHT exist but are missing.
        
        Output Schema: JSON matching CausalGraph structure (nodes, edges, identified_confounders, validity_assessment).
        Example:
        {{
          "nodes": [{{"name": "X", "variable_type": "TREATMENT", "description": "..."}}],
          "edges": [{{"source": "X", "target": "Y", "description": "X causes Y"}}],
          "identified_confounders": ["Age"],
          "validity_assessment": "VALID"
        }}
        """
        
        try:
            response = self.model.generate_content(
                prompt,
                generation_config={
                    "response_mime_type": "application/json"
                }
            )
            data = json.loads(response.text)
            
            # Handle list wrapping if any
            if isinstance(data, list):
                data = data[0]
                
            return CausalGraph(**data)
            
        except Exception as e:
            print(f"Error building causal graph: {e}")
            # Fallback empty graph
            return CausalGraph(
                nodes=[], 
                edges=[], 
                identified_confounders=[], 
                validity_assessment="UNCERTAIN"
            )
