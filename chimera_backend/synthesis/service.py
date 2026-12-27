import os
import json
import datetime
from typing import List, Optional
from pydantic import BaseModel
from chimera_backend.common.schemas import ExperimentBlueprint, Claim, Variable
from chimera_backend.reasoning.service import ReasoningService

class SynthesisService:
    def __init__(self):
         # Initialize Vertex AI
        # Initialize LLM via Factory
        from chimera_backend.common.llm_provider import LLMFactory
        # Upgrade to Gemini 3.0 Pro Preview (Unified SDK)
        self.model = LLMFactory.get_model('gemini-3-pro-preview')
        
        self.reasoning = ReasoningService()

    def determine_stat_test(self, variables: List[Variable]) -> str:
        """
        Determine appropriate statistical test based on variables (Decision Tree).
        Simplified logic for demonstration.
        """
        print("Determining statistical test...")
        num_continuous = 0
        num_categorical = 0
        categorical_levels = 0
        
        # Heuristic analysis of variables (mock logic as Variable schema is simple)
        for var in variables:
            # In a real app, Variable would have a 'type' field
            if "group" in var.name.lower() or "condition" in var.name.lower():
                num_categorical += 1
                categorical_levels = 2 # Assumption
            else:
                num_continuous += 1
                
        if num_continuous == 1 and num_categorical == 1:
            if categorical_levels == 2:
                return "Student's t-test"
            else:
                return "One-way ANOVA"
        elif num_continuous >= 1 and num_categorical >= 2:
             return "Two-way ANOVA"
             
        return "General Linear Model (Fallback)"

    async def generate_blueprint(self, claims: List[Claim], job_id: str) -> ExperimentBlueprint:
        """
        Generate experiment blueprint using RAG and grounded generation.
        """
        print("Generating blueprint...")
        
        # Prepare context from claims
        context = ""
        for c in claims:
            context += f"- {c.text} (Verified: {c.verification_status})\n"
            for ev in c.evidence:
                if ev.population:
                    context += f"  > Population: {ev.population}, N={ev.sample_size}, p={ev.p_value}\n"
        
        prompt = f"""
        Based on the following verified scientific claims and their context, identify the most IMPORTANT research hypotheses.
        
        Claims:
        {context}
        
        Task:
        Generate 3-5 DISTINCT and IMPORTANT hypotheses. Each should:
        1. Be testable and specific
        2. Address a key finding or gap in the claims
        3. Have clear independent/dependent variables
        4. Include practical procedure steps
        5. Specify appropriate statistical test
        
        Output: JSON object with "hypotheses" array containing experiment blueprints.
        Schema:
        {{
          "hypotheses": [
            {{
              "title": "...",
              "hypothesis": "...",
              "variables": [{{"name": "X", "description": "...", "unit": "kg"}}],
              "procedure_steps": ["Step 1", "Step 2"],
              "statistical_test": "t-test",
              "priority": "HIGH"
            }}
          ]
        }}
        """
        
        # Define schema for LLM generation
        class GenerationVariable(BaseModel):
            name: str = ""
            description: str = ""
            unit: Optional[str] = None
            class Config:
                extra = "ignore"

        class BlueprintGenerationModel(BaseModel):
            title: str = ""
            hypothesis: str = ""
            variables: Optional[List[GenerationVariable]] = []
            procedure_steps: Optional[List[str]] = []
            statistical_test: str = ""
            priority: Optional[str] = "MEDIUM"
            class Config:
                extra = "ignore"

        try:
            # Enforcing JSON output (without strict schema object)
            response = self.model.generate_content(
                prompt,
                generation_config={
                    "response_mime_type": "application/json"
                }
            )
            # Hyper-Robust JSON Extraction
            raw_text = response.text.strip()
            try:
                # Find the first '{' and the last '}'
                import re
                json_match = re.search(r'(\{.*\})', raw_text, re.DOTALL)
                if json_match:
                    clean_json = json_match.group(1)
                    data = json.loads(clean_json)
                else:
                    # Fallback: Try raw load
                    data = json.loads(raw_text)
            except Exception as parse_err:
                 print(f"JSON Parsing Failed: {parse_err}. Raw: {raw_text[:100]}...")
                 # Last resort: Try fixing common LLM syntax errors
                 clean_json = raw_text.replace("```json", "").replace("```", "")
                 data = json.loads(clean_json)
            
            # Handle multiple hypotheses
            hypotheses_list = []
            if isinstance(data, dict) and 'hypotheses' in data:
                hypotheses_list = data['hypotheses']
                print(f"Found 'hypotheses' key with {len(hypotheses_list)} items")
            elif isinstance(data, list):
                hypotheses_list = data
                print(f"Data is list with {len(hypotheses_list)} items")
            else:
                # Single hypothesis returned, wrap in list
                hypotheses_list = [data]
                print(f"Single object, wrapped in list. Keys: {data.keys() if isinstance(data, dict) else 'N/A'}")
            
            # Generate blueprints for all hypotheses
            blueprints = []
            for idx, hyp_data in enumerate(hypotheses_list):
                try:
                    print(f"Processing hypothesis {idx+1}: title={hyp_data.get('title', 'N/A')[:50]}")
                    
                    # Handle variables - ensure they're valid dicts
                    raw_vars = hyp_data.get('variables', [])
                    parsed_vars = []
                    for v in raw_vars:
                        if isinstance(v, dict):
                            try:
                                parsed_vars.append(Variable(**v))
                            except Exception as var_err:
                                print(f"  Skipping invalid variable: {var_err}")
                        else:
                            parsed_vars.append(v)
                    
                    blueprint = ExperimentBlueprint(
                        job_id=f"{job_id}_h{idx+1}",
                        title=hyp_data.get('title', f'Hypothesis {idx+1}'),
                        hypothesis=hyp_data.get('hypothesis', 'No hypothesis generated'),
                        variables=parsed_vars,
                        procedure_steps=hyp_data.get('procedure_steps', []),
                        statistical_test=hyp_data.get('statistical_test', 'N/A'),
                        fragility_score=0.0,
                        priority=hyp_data.get('priority', 'MEDIUM')
                    )
                    blueprints.append(blueprint)
                    print(f"  Successfully created blueprint for: {blueprint.title[:50]}")
                except Exception as bp_err:
                    print(f"Skipping hypothesis {idx+1}: {bp_err}")
            
            print(f"Total blueprints created: {len(blueprints)}")
            
            # Return first blueprint for backward compatibility, but store all
            primary_blueprint = blueprints[0] if blueprints else ExperimentBlueprint(
                job_id=job_id,
                title="Generation Failed",
                hypothesis="N/A",
                variables=[],
                procedure_steps=[],
                statistical_test="N/A",
                fragility_score=1.0
            )
            
            # ------------------------------------------------------------------
            # Build Causal Graphs for ALL Hypotheses
            # ------------------------------------------------------------------
            try:
                from chimera_backend.reasoning.causal_service import CausalGraphService
                causal_service = CausalGraphService()
                
                for bp in blueprints:
                    try:
                        vars_dict = [{"name": v.name, "description": v.description} for v in bp.variables]
                        causal_graph = await causal_service.build_causal_graph(bp.hypothesis, vars_dict)
                        bp.causal_graph = causal_graph.model_dump()
                        
                        if causal_graph.identified_confounders:
                            confounders_str = ", ".join(causal_graph.identified_confounders)
                            bp.procedure_steps.append(
                                f"CRITICAL CONTROL: Confounders identified: {confounders_str}. Ensure these are controlled."
                            )
                            bp.fragility_score += 0.2
                            
                        if causal_graph.validity_assessment != "VALID":
                            bp.hypothesis += f" [CAUTION: {causal_graph.validity_assessment}]"
                            
                        print(f"Built causal graph for: {bp.title[:40]}")
                    except Exception as cg_err:
                        print(f"Causal graph failed for {bp.title[:30]}: {cg_err}")
                        bp.causal_graph = None
            except Exception as e:
                print(f"Causal Graph service init failed: {e}")
            # ------------------------------------------------------------------
            
            # Store all hypotheses in the primary blueprint for frontend (with causal graphs)
            primary_blueprint.all_hypotheses = [{
                "title": bp.title,
                "hypothesis": bp.hypothesis,
                "variables": [v.model_dump() for v in bp.variables],
                "procedure_steps": bp.procedure_steps,
                "statistical_test": bp.statistical_test,
                "priority": getattr(bp, 'priority', 'MEDIUM'),
                "causal_graph": bp.causal_graph  # Include causal graph for each hypothesis!
            } for bp in blueprints]
            
            # Override stat test with deterministic logic check
            deterministic_test = self.determine_stat_test(primary_blueprint.variables)
            primary_blueprint.statistical_test = f"{primary_blueprint.statistical_test} (Verified by Logic: {deterministic_test})"
            
            return primary_blueprint
            
        except Exception as e:
            print(f"Error generating blueprint: {e}")
            if 'response' in locals() and hasattr(response, 'text'):
                print(f"Raw response: {response.text}")
            # Return dummy on failure
            return ExperimentBlueprint(
                job_id=job_id,
                title="Generation Failed",
                hypothesis="N/A",
                variables=[],
                procedure_steps=["Error during generation"],
                statistical_test="N/A",
                fragility_score=1.0
            )

    async def compile_output(self, blueprint: ExperimentBlueprint) -> str:
        """
        Compile final markdown report.
        Returns the path to the generated file.
        """
        print("Compiling output...")
        
        output_dir = os.getenv("TEMP_DIR", "/tmp/outputs")
        os.makedirs(output_dir, exist_ok=True)
        filename = f"{output_dir}/{blueprint.job_id}_blueprint.md"
        
        md_content = f"""# {blueprint.title}
        
**Job ID**: {blueprint.job_id}
**Date**: {blueprint.generated_at}
**Fragility Score**: {blueprint.fragility_score}

## Hypothesis
{blueprint.hypothesis}

## Variables
"""
        for var in blueprint.variables:
            md_content += f"- **{var.name}**: {var.description} ({var.unit})\n"
            
        md_content += f"\n## Statistical Test\n{blueprint.statistical_test}\n"
        
        md_content += "\n## Procedure\n"
        for i, step in enumerate(blueprint.procedure_steps):
            md_content += f"{i+1}. {step}\n"
            
        with open(filename, "w") as f:
            f.write(md_content)
            
        return filename
