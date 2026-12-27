import os
import shutil
import uuid
from typing import List, BinaryIO
from fastapi import UploadFile, HTTPException
from pypdf import PdfReader
import io
import fitz
import PIL.Image
import chromadb
from chromadb.config import Settings
from chimera_backend.common.schemas import ProcessingJob

class IngestionService:
    def __init__(self):
        # Connect to ChromaDB
        chroma_impl = os.getenv("APP_CHROMA_MODE", "http")
        
        if chroma_impl == "ephemeral":
             print("Using Ephemeral ChromaDB Client (In-Memory)")
             self.chroma_client = chromadb.EphemeralClient()
        else:
            chroma_url = os.getenv("CHROMA_DB_URL", "http://localhost:8000")
            try:
                host, port = chroma_url.split("://")[1].split(":")
                self.chroma_client = chromadb.HttpClient(host=host, port=int(port))
            except Exception as e:
                print(f"Warning: Could not connect to ChromaDB server ({e}). Falling back to Ephemeral.")
                self.chroma_client = chromadb.EphemeralClient()

        self.collection = self.chroma_client.get_or_create_collection(name="chimera_claims")
        self.temp_dir = os.getenv("TEMP_DIR", "/tmp/uploads")
        os.makedirs(self.temp_dir, exist_ok=True)
        
        # Initialize LLM via Factory (Dual SDK Support)
        # Initialize LLM via Factory (Dual SDK Support)
        from chimera_backend.common.llm_provider import LLMFactory
        self.model = LLMFactory.get_model("gemini-3-pro-preview")
        self.provider = os.getenv("LLM_PROVIDER", "vertex").lower()

    async def check_ip_compliance(self, client_ip: str) -> bool:
        """
        Simulate IP compliance check.
        """
        blocked_ips = ["0.0.0.0", "127.0.0.666"] # Example blocklist
        if client_ip in blocked_ips:
            return False
        return True

    async def upload_pdf(self, file: UploadFile, job_id: str, client_ip: str = "127.0.0.1") -> str:
        """
        Securely upload PDF to temporary storage.
        """
        if not await self.check_ip_compliance(client_ip):
            raise HTTPException(status_code=403, detail="IP address not compliant.")

        if not file.filename.endswith(".pdf"):
             raise HTTPException(status_code=400, detail="Invalid file type. Only PDFs allowed.")

        file_path = os.path.join(self.temp_dir, f"{job_id}_{file.filename}")
        
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
            
        print(f"Uploaded PDF for job {job_id} to {file_path}")
        return file_path

    async def parse_pdf(self, file_path: str, strategy: str = "vlm_full") -> list:
        """
        Parse PDF contents synchronously - all pages at once (Batch Mode).
        Returns a list of all page chunks.
        """
        print(f"Parsing PDF: {file_path} (Strategy: {strategy}, Mode: BATCH)")
        
        doc = None
        chunks = []
        try:
            doc = fitz.open(file_path)
            total_pages = len(doc)
            print(f"PDF has {total_pages} pages. Processing all at once...")
            
            for page_num in range(total_pages):
                page = doc.load_page(page_num)
                
                if strategy == "hybrid":
                    text = await self._parse_page_hybrid(page)
                    method = "hybrid-vlm"
                else:
                    text = await self._parse_page_full_vlm(page)
                    method = "full-vlm"
                
                chunk = {
                    "text": text,
                    "metadata": {
                        "page_number": page_num + 1,
                        "total_pages": total_pages,
                        "source": os.path.basename(file_path),
                        "parsing_method": method
                    }
                }
                chunks.append(chunk)
                print(f"  Processed page {page_num + 1}/{total_pages}")
            
            return chunks
            
        except Exception as e:
            print(f"Error parsing PDF: {e}")
            raise RuntimeError(f"Failed to parse PDF: {str(e)}")
        finally:
            if doc:
                doc.close()

    async def _parse_page_full_vlm(self, page) -> str:
        """
        Render full page as image and send to Gemini.
        """
        try:
            pix = page.get_pixmap()
            img_data = pix.tobytes("png")
            
            # Unified SDK expects PIL.Image for both Vertex and AI Studio
            import PIL.Image as PILImage
            import io
            image = PILImage.open(io.BytesIO(img_data))
            
            prompt = """
            Transcribe this scientific paper page into clean Markdown.
            - Convert tables into Markdown tables.
            - Describe charts/figures in detail within [Figure: description] brackets.
            - Ignore headers/footers unless relevant.
            """
            response = self.model.generate_content([prompt, image])
            text = response.text
            
            # --- DEBUG PROBE FOR USER VERIFICATION ---
            print(f"--- [DEBUG] Page VLM Result (First 500 chars) ---")
            print(text[:500])
            if "|" in text:
                print("--- [DEBUG] Table Detected in this page ✅")
            if "Figure" in text or "Chart" in text:
                print("--- [DEBUG] Figure/Chart Description Detected ✅")
            # -----------------------------------------
            
            return text
        except Exception as e:
            print(f"Full VLM Error: {e}")
            return page.get_text()

    async def _parse_page_hybrid(self, page) -> str:
        """
        Extract text via PyMuPDF (fast/free).
        Identify images/figures, crop them, describe via Gemini, and inject descriptions.
        """
        try:
            # 1. Get Base Text
            text = page.get_text()
            
            # 2. Extract Images
            image_descriptions = []
            image_list = page.get_images()
            
            for img_index, img in enumerate(image_list):
                xref = img[0]
                base_image = page.parent.extract_image(xref)
                image_bytes = base_image["image"]
                
                # Check size to avoid tiny icons/logos
                if len(image_bytes) < 5000: # heuristic: skip small images < 5KB
                    continue
                    
                # Unified SDK expects PIL.Image for both Vertex and AI Studio
                import PIL.Image as PILImage
                import io
                image = PILImage.open(io.BytesIO(image_bytes))
                
                prompt = """
                Describe this scientific figure or table in detail.
                - If it's a chart, describe the trends, axes, and significant data points.
                - If it's a table, transcribe it to Markdown.
                - Be concise but complete.
                """
                try:
                    response = self.model.generate_content([prompt, image])
                    desc = response.text.strip()
                    image_descriptions.append(f"\n[Figure/Table Detected: {desc}]\n")
                except:
                    pass
            
            # 3. Stitch
            # Append descriptions to the end of the page text (simplest stitching strategy)
            full_content = text + "\n" + "\n".join(image_descriptions)
            return full_content
            
        except Exception as e:
            print(f"Hybrid Parse Error: {e}")
            return page.get_text()

    async def index_content(self, job_id: str, content: List[dict]):
        """
        Embed and index content into the Vector DB.
        """
        print(f"Indexing {len(content)} chunks for job {job_id}")
        
        ids = [f"{job_id}_{i}" for i in range(len(content))]
        documents = [chunk["text"] for chunk in content]
        metadatas = [chunk["metadata"] for chunk in content]
        
        # Add job_id to metadata
        for m in metadatas:
            m["job_id"] = job_id

        self.collection.upsert(
            ids=ids,
            documents=documents,
            metadatas=metadatas
        )
        print("Indexing complete.")
