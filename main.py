import os
import shutil
import json

# Load environment variables from .env file
from dotenv import load_dotenv
load_dotenv()

print("DEBUG: Importing FastAPI...")
from fastapi import FastAPI, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse, JSONResponse
import uvicorn
import asyncio

try:
# Direct Service Imports to bypass Prefect overhead
    from chimera_backend.ingestion.service import IngestionService
    from chimera_backend.reasoning.service import ReasoningService
    from chimera_backend.synthesis.service import SynthesisService
    
    # Import API routers for multi-paper support
    from chimera_backend.api.projects import router as projects_router
    from chimera_backend.api.papers import router as papers_router
    from chimera_backend.api.ingestion import router as ingestion_router
    from chimera_backend.api.analysis import router as analysis_router
    
    print("DEBUG: Creating App...")
    app = FastAPI(title="Project Chimera API", version="2.0.0")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    # Include API routers
    app.include_router(projects_router, prefix="/api")
    app.include_router(papers_router, prefix="/api")
    app.include_router(ingestion_router, prefix="/api")
    app.include_router(analysis_router, prefix="/api")

except Exception as e:
    import traceback
    print("CRITICAL IMPORT ERROR:")
    traceback.print_exc()
    error_msg = str(e)
    app = FastAPI(title="Chimera (Failed State)")
    @app.get("/")
    def fail_root():
        return {"status": "CRITICALLY FAILED", "error": error_msg}

@app.get("/")
async def root():
    return {"status": "Chimera Scientific Engine Online", "version": "1.0.0"}

async def sse_generator(file_path: str, job_id: str):
    """
    Directly orchestrates the AI Services and yields SSE events.
    Bypasses Prefect to avoid timeouts on Cloud Run.
    """
    try:
        # --- Phase 1: Ingestion ---
        # Inject 100KB padding to force-flush Cloud Run/LB buffers immediately
        padding = " " * 100000 
        yield f"data: {json.dumps({'type': 'log', 'message': 'Initializing Ingestion Service...', 'padding': padding})}\n\n"
        ingestor = IngestionService()
        
        yield f"data: {json.dumps({'type': 'log', 'message': 'Parsing PDF (Vision/Hybrid Mode - Batch)...'})}\n\n"
        
        # Synchronous batch processing - all pages at once
        chunks = await ingestor.parse_pdf(file_path, strategy="vlm_full")
        
        yield f"data: {json.dumps({'type': 'log', 'message': f'Processed {len(chunks)} pages successfully.'})}\n\n"
        
        yield f"data: {json.dumps({'type': 'log', 'message': f'Indexing {len(chunks)} pages into Vector DB...'})}\n\n"
        await ingestor.index_content(job_id, chunks)

        # --- Phase 2: Reasoning ---
        yield f"data: {json.dumps({'type': 'log', 'message': 'Initializing Reasoning Engine (Gemini 3.0 Pro)...'})}\n\n"
        reasoner = ReasoningService()
        
        full_text = "\\n".join([c['text'] for c in chunks])
        
        yield f"data: {json.dumps({'type': 'log', 'message': 'Extracting Scientific Claims...'})}\n\n"
        # Truncate slightly if massive to prevent 413, though 1.5 Pro handles 2M tokens
        claims = await reasoner.extract_claims(full_text[:500000]) 
        
        yield f"data: {json.dumps({'type': 'log', 'message': f'Validating {len(claims)} claims against evidence...'})}\n\n"
        validated_claims = await reasoner.validate_citations(claims)
        
        yield f"data: {json.dumps({'type': 'log', 'message': 'Adjudicating conflicts...'})}\n\n"
        final_claims = await reasoner.adjudicate_claims(validated_claims)

        # --- Phase 3: Synthesis ---
        yield f"data: {json.dumps({'type': 'log', 'message': 'Initializing Synthesis Engine...'})}\n\n"
        synthesizer = SynthesisService()
        
        yield f"data: {json.dumps({'type': 'log', 'message': 'Generating Causal Graph & Experiment Blueprint...'})}\n\n"
        
        # STRICT CHECK: If no claims were extracted, FAIL instead of hallucinating
        if not final_claims:
            error_msg = "CRITICAL: Claim extraction failed - 0 claims extracted from paper. Cannot proceed."
            print(f"[{job_id}] {error_msg}")
            raise ValueError(error_msg)
        
        blueprint = await synthesizer.generate_blueprint(final_claims, job_id)
        
        yield f"data: {json.dumps({'type': 'log', 'message': 'Compiling Final Report...'})}\n\n"
        output_path = await synthesizer.compile_output(blueprint)
        
        with open(output_path, "r") as f:
            report_content = f.read()
            
        # Final Payload
        result_payload = {
            "type": "result",
            "report": report_content,
            "causal_graph": blueprint.causal_graph if blueprint.causal_graph else None,
            "all_hypotheses": blueprint.all_hypotheses if hasattr(blueprint, 'all_hypotheses') and blueprint.all_hypotheses else None
        }
        yield f"data: {json.dumps(result_payload)}\n\n"

    except Exception as e:
        import traceback
        traceback.print_exc()
        yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"
    
    finally:
        # Critical Resource Cleanup for Cloud Run
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
                print(f"[{job_id}] Cleaned up temp file: {file_path}")
            except Exception as cleanup_error:
                print(f"[{job_id}] Cleanup Warning: {cleanup_error}")

@app.post("/analyze")
async def analyze_pdf(file: UploadFile = File(...)):
    """
    Upload a PDF and stream the analysis logs + result.
    """
    job_id = f"job_{os.urandom(4).hex()}"
    
    temp_dir = os.getenv("TEMP_DIR", "/tmp")
    os.makedirs(temp_dir, exist_ok=True)
    file_path = os.path.join(temp_dir, f"{job_id}_{file.filename}")
    
    try:
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
            
        print(f"[{job_id}] Received PDF: {file.filename}")
        
        return StreamingResponse(
            sse_generator(file_path, job_id),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "X-Accel-Buffering": "no",
                "Connection": "keep-alive"
            }
        )

    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})

if __name__ == "__main__":
    port = int(os.getenv("PORT", 8080))
    uvicorn.run(app, host="0.0.0.0", port=port)
