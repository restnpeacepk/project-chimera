import asyncio
import os
import pandas as pd
import numpy as np
from chimera_backend.ingestion.service import IngestionService
from chimera_backend.reasoning.service import ReasoningService
from chimera_backend.synthesis.service import SynthesisService
from chimera_backend.analysis.service import AnalysisService
from chimera_backend.common.schemas import ProcessingJob

async def run_full_system_test():
    print("==================================================")
    print("PROJECT CHIMERA: FINAL END-TO-END SYSTEM TEST")
    print("==================================================")
    
    job_id = "final_test_job"
    pdf_path = "sample.pdf"
    
    if not os.path.exists(pdf_path):
        print(f"Error: {pdf_path} not found. Please provide a sample PDF.")
        return

    # ----------------------------------------------------------------
    # 1. Ingestion (Hybrid Mode)
    # ----------------------------------------------------------------
    print("\n[Phase 1] Ingestion (Mode: Hybrid)...")
    ingestor = IngestionService()
    chunks = await ingestor.parse_pdf(pdf_path, strategy="hybrid")
    await ingestor.index_content(job_id, chunks)
    print(f"[OK] Indexed {len(chunks)} chunks.")

    # ----------------------------------------------------------------
    # 2. Reasoning (NLI + Extraction)
    # ----------------------------------------------------------------
    print("\n[Phase 2] Reasoning (Claim Extraction & NLI Validation)...")
    reasoner = ReasoningService()
    full_text = "\n".join([c['text'] for c in chunks])
    # truncate for speed in test
    claims = await reasoner.extract_claims(full_text[:20000])
    print(f"[OK] Extracted {len(claims)} claims.")
    
    # Validate
    validated_claims = await reasoner.validate_citations(claims)
    verified_count = sum(1 for c in validated_claims if "VERIFIED" in str(c.verification_status))
    print(f"[OK] NLI Verification Complete. Verified Claims: {verified_count}/{len(claims)}")

    # ----------------------------------------------------------------
    # 3. Synthesis (Causal DAG + Blueprint)
    # ----------------------------------------------------------------
    print("\n[Phase 3] Synthesis (Causal Analysis & Blueprint Design)...")
    synthesizer = SynthesisService()
    blueprint = await synthesizer.generate_blueprint(validated_claims, job_id)
    print(f"[OK] Generated Blueprint: '{blueprint.title}'")
    print(f"[OK] Hypothesis: {blueprint.hypothesis}")
    
    if "CAUTION" in blueprint.hypothesis:
        print("[OK] Causal Check Active: Caution flag detected (Good!)")
    
    # ----------------------------------------------------------------
    # 4. The "Wet Lab" Simulation (Data Gen + Analysis)
    # ----------------------------------------------------------------
    print("\n[Phase 4] The Wet Lab (Simulation & Code Execution)...")
    
    # Simulate Data Generation based on the specific blueprint
    # We will assume a simple 2-group comparison for the test to succeed generically
    data_path = f"./outputs/{job_id}_raw_data.csv"
    os.makedirs("./outputs", exist_ok=True)
    
    print(f"Generating dummy data for variables: {[v.name for v in blueprint.variables]}...")
    
    # Create generic dummy data matching the blueprint's variable count roughly
    # This is a 'dumb' simulation just to test the Analysis Service's ability to read generic CSVs
    n = 20
    data = {}
    for i, var in enumerate(blueprint.variables):
        if i == 0: # Treatment
            data[var.name] = ["Control"] * (n//2) + ["Treatment"] * (n//2)
        else: # Outcome (assumed numeric)
            # Create a difference
            data[var.name] = np.concatenate([
                np.random.normal(50, 5, n//2),
                np.random.normal(60, 5, n//2) # Effect exists
            ])
            
    df = pd.DataFrame(data)
    df.to_csv(data_path, index=False)
    print(f"[OK] Created dummy data at {data_path}")
    
    # Run Analysis Service
    analyzer = AnalysisService()
    result = await analyzer.analyze_data(blueprint, data_path)
    
    print("\n--- Analysis Result ---")
    print(result)
    
    if "p_value" in result:
        print("[OK] SUCCESS: Analysis Service generated and executed code successfully.")
    else:
        print("[FAIL] FAILURE: Analysis Service failed to return p_value.")

    print("\n==================================================")
    print("TEST COMPLETE")
    print("==================================================")

if __name__ == "__main__":
    asyncio.run(run_full_system_test())
