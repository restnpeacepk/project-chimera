import asyncio
import os
import pandas as pd
import numpy as np
from chimera_backend.analysis.service import AnalysisService
from chimera_backend.common.schemas import ExperimentBlueprint, Variable

# Mock Blueprint (simulating what the LLM produced)
blueprint = ExperimentBlueprint(
    job_id="test_wet_lab",
    title="Effect of Caffeine on Coding Speed",
    hypothesis="Caffeine increases coding speed.",
    variables=[
        Variable(name="Caffeine Group", description="Treatment vs Control", unit="Category"),
        Variable(name="Lines of Code", description="Code written in 1 hour", unit="LOC")
    ],
    procedure_steps=[],
    statistical_test="Independent Samples t-test",
    fragility_score=0.1
)

def generate_dummy_data(file_path: str):
    print(f"Generating dummy data at {file_path}...")
    np.random.seed(42)
    
    # Control Group (No Caffeine)
    n = 30
    control_loc = np.random.normal(loc=50, scale=10, size=n)
    control_group = ["Control"] * n
    
    # Treatment Group (Caffeine) -> Mean shift +20 LOC
    treatment_loc = np.random.normal(loc=70, scale=12, size=n)
    treatment_group = ["Caffeine"] * n
    
    df = pd.DataFrame({
        "Caffeine Group": control_group + treatment_group,
        "Lines of Code": np.concatenate([control_loc, treatment_loc])
    })
    
    df.to_csv(file_path, index=False)
    print("Dummy data generated.")

async def run_wet_lab():
    # 1. Generate Data
    data_path = "./outputs/test_data.csv"
    os.makedirs("./outputs", exist_ok=True)
    generate_dummy_data(data_path)
    
    # 2. Analyze
    service = AnalysisService()
    result = await service.analyze_data(blueprint, data_path)
    
    print("\n--- Wet Lab Results ---")
    print(result)
    
    if "p_value" in result:
        print(f"\nConclusion: p={result.get('p_value')}")
        if result['p_value'] < 0.05:
             print("SIGNIFICANT RESULT (Expected)")
        else:
             print("NON-SIGNIFICANT RESULT (Unexpected)")
    else:
        print("Analysis failed to return p_value.")

if __name__ == "__main__":
    asyncio.run(run_wet_lab())
