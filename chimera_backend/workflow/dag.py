from prefect import flow, task
from chimera_backend.ingestion.service import IngestionService
from chimera_backend.reasoning.service import ReasoningService
from chimera_backend.synthesis.service import SynthesisService

# Services will be instantiated inside tasks to ensure lazy loading and better error handling
# ingestion = IngestionService()
# reasoning = ReasoningService()
# synthesis = SynthesisService()

@task(retries=3, retry_delay_seconds=10)
async def step_ingest(pdf_path: str, job_id: str):
    """
    Step 1: Parse and Index
    Parsing assumes file is already uploaded/present at pdf_path.
    """
    from chimera_backend.ingestion.service import IngestionService
    ingestion = IngestionService()
    
    print(f"Starting ingestion for {pdf_path}")
    chunks = await ingestion.parse_pdf(pdf_path)
    await ingestion.index_content(job_id, chunks)
    return chunks

@task(retries=2, retry_delay_seconds=5)
async def step_reason(chunks: list, job_id: str):
    """
    Step 2: Extract, Validate, and Adjudicate Logic
    """
    from chimera_backend.reasoning.service import ReasoningService
    reasoning = ReasoningService()

    print("Starting reasoning...")
    # Concatenate all text for this simple pass (chunks might be large)
    # In production, iterate or map-reduce
    full_text = "\n".join([c['text'] for c in chunks])
    
    # Extract
    claims = await reasoning.extract_claims(full_text) # Process full text (Gemini Pro has 1M+ context)
    
    # Validate
    validated_claims = await reasoning.validate_citations(claims)
    
    # Adjudicate
    final_claims = await reasoning.adjudicate_claims(validated_claims)
    
    return final_claims

@task
async def step_synthesize(claims: list, job_id: str):
    """
    Step 3: Generate Blueprint and Compile
    """
    from chimera_backend.synthesis.service import SynthesisService
    synthesis = SynthesisService()

    print("Starting synthesis...")
    blueprint = await synthesis.generate_blueprint(claims, job_id)
    output_path = await synthesis.compile_output(blueprint)
    return output_path, blueprint

@flow(name="Chimera Pipeline")
async def chimera_flow(pdf_path: str, job_id: str):
    chunks = await step_ingest(pdf_path, job_id)
    # Check if empty
    if not chunks:
        print("No chunks parsed. Aborting.")
        return None
        
    claims = await step_reason(chunks, job_id)
    output_path, blueprint = await step_synthesize(claims, job_id)
    
    print(f"Workflow completed. Output at {output_path}")
    return output_path, blueprint.dict()

async def chimera_flow_generator(pdf_path: str, job_id: str):
    """
    Generator version of the flow for SSE.
    """
    yield {"type": "log", "message": "Initiating Chimera Pipeline..."}
    
    # Step 1: Ingest
    yield {"type": "log", "message": "Ingesting and chunking PDF..."}
    chunks = await step_ingest(pdf_path, job_id)
    if not chunks:
        yield {"type": "error", "message": "No text content found in PDF."}
        return

    # Step 2: Reason
    yield {"type": "log", "message": "Analyzing scientific claims and evidence..."}
    claims = await step_reason(chunks, job_id)

    # Step 3: Synthesize
    yield {"type": "log", "message": "Synthesizing experiment blueprint and Causal Graph..."}
    output_path, blueprint = await step_synthesize(claims, job_id)
    
    # Final Result
    with open(output_path, "r") as f:
         report_content = f.read()
            
    yield {
        "type": "result",
        "job_id": job_id,
        "report": report_content,
        "causal_graph": blueprint.dict().get("causal_graph")
    }

if __name__ == "__main__":
    import asyncio
    # For testing, ensure a dummy PDF exists or catch error
    try:
        asyncio.run(chimera_flow("sample.pdf", "job_test_1"))
    except Exception as e:
        print(f"Run failed (expected if sample.pdf missing): {e}")
