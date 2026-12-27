import os
import io
import subprocess
import pandas as pd
import vertexai
from vertexai.generative_models import GenerativeModel
from typing import Dict, Any

class AnalysisService:
    def __init__(self):
        # Initialize Vertex AI
        project_id = os.getenv("GOOGLE_CLOUD_PROJECT", "totemic-web-445723-n2")
        location = os.getenv("GOOGLE_CLOUD_REGION", "us-central1")
        vertexai.init(project=project_id, location=location)
        self.model = GenerativeModel('gemini-2.0-flash-exp')
        self.sandbox_dir = os.getenv("TEMP_DIR", "/tmp/sandbox")
        os.makedirs(self.sandbox_dir, exist_ok=True)

    async def analyze_data(self, blueprint: Any, data_path: str) -> Dict[str, Any]:
        """
        1. Read the CSV data.
        2. Generate a Python script based on the Blueprint to analyze the data.
        3. Execute the script.
        4. Return the results.
        """
        print(f"Analyzing data from {data_path} based on blueprint '{blueprint.title}'...")
        
        # Load header to give context to LLM
        try:
            df = pd.read_csv(data_path)
            headers = list(df.columns)
            preview = df.head().to_markdown()
        except Exception as e:
            return {"error": f"Failed to read CSV: {e}"}

        # Generate Analysis Code
        prompt = f"""
        You are a Computational Scientist. Write a Python script to analyze the following dataset.
        
        Experiment Title: {blueprint.title}
        Hypothesis: {blueprint.hypothesis}
        Variables: {[v.name for v in blueprint.variables]}
        Statistical Test: {blueprint.statistical_test}
        
        Dataset File Path: "{data_path}"
        Columns: {headers}
        Data Preview:
        {preview}
        
        Task:
        Write a robust Python script that:
        1. Loads the dataset using pandas.
        2. Performs the specified statistical test (using scipy.stats or statsmodels).
        3. Prints the results to STDOUT in a JSON format: {{ "p_value": float, "stat": float, "conclusion": "..." }}
        4. Saves a plot to '{self.sandbox_dir}/plot.png' (optional but recommended).
        
        Constraints:
        - import pandas, scipy.stats, matplotlib.pyplot, json
        - If using statsmodels, use: `import statsmodels.api as sm` AND `import statsmodels.formula.api as smf`.
        - Handle missing data or errors gracefully.
        - CRITICAL: When filling missing values with mean, use `df.fillna(df.mean(numeric_only=True))` to avoid errors with string columns.
        - Output ONLY the JSON result to stdout at the very end.
        - Do not print anything else to stdout.
        - Wrap code in ```python ... ``` blocks.
        """
        
        try:
            response = self.model.generate_content(prompt)
            code = self._extract_code(response.text)
            
            # Save Code
            script_path = os.path.join(self.sandbox_dir, "analysis_script.py")
            with open(script_path, "w") as f:
                f.write(code)
                
            # Execute Code
            # SECURITY WARNING: Executing LLM Code. In prod, use Docker.
            print("Executing analysis script...")
            result = subprocess.run(
                ["python", script_path], 
                capture_output=True, 
                text=True, 
                timeout=30
            )
            
            if result.returncode != 0:
                print(f"Script Error: {result.stderr}")
                return {"error": "Execution failed", "stderr": result.stderr}
            
            # Parse Output
            try:
                # Find JSON in stdout
                import json
                output_str = result.stdout.strip()
                # Attempt to find the last brace block
                start = output_str.find("{")
                end = output_str.rfind("}") + 1
                if start != -1 and end != -1:
                    json_str = output_str[start:end]
                    analysis_result = json.loads(json_str)
                    return analysis_result
                else:
                    return {"error": "No JSON output found", "stdout": output_str}
            except Exception as e:
                return {"error": f"Failed to parse output: {e}", "stdout": result.stdout}
                
        except Exception as e:
            print(f"Analysis failed: {e}")
            return {"error": str(e)}

    def _extract_code(self, text: str) -> str:
        if "```python" in text:
            return text.split("```python")[1].split("```")[0].strip()
        if "```" in text:
            return text.split("```")[1].split("```")[0].strip()
        return text
