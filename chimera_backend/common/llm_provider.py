import os
from typing import List
from google import genai
from google.genai import types

class UnifiedGeminiModel:
    """
    Wrapper around the Unified Google Gen AI SDK (google-genai).
    Supports both Vertex AI and AI Studio (Gemini API) seamlessly.
    """
    def __init__(self, client: genai.Client, model_name: str):
        self.client = client
        self.model_name = model_name

    def generate_content(self, contents, config=None, **kwargs) -> types.GenerateContentResponse:
        """
        Unified generate_content method.
        Adapts old-style calls (generation_config, safety_settings) to new SDK's config object.
        """
        # 1. Compatibility Adapter for Legacy Service Calls
        generation_config = kwargs.get("generation_config")
        safety_settings = kwargs.get("safety_settings")
        
        if config is None:
            # Create a fresh config if none provided
            # Check if it's a "Thinking" model (Gemini 3 Pro) - Default to High Thinking
            thinking_config = None
            if "gemini-3" in self.model_name and "thinking" not in self.model_name: 
                 # explicit thinking model variants might not need this, but pro-preview does
                 thinking_config = types.ThinkingConfig(thinking_level=types.ThinkingLevel.HIGH)

            # Map legacy 'generation_config' dict (e.g. response_mime_type) to new GenerateContentConfig
            response_mime_type = None
            if generation_config and isinstance(generation_config, dict):
                response_mime_type = generation_config.get("response_mime_type")
            
            # Default Safety Settings: BLOCK_NONE for Scientific Analysis
            if not safety_settings:
                safety_settings = [
                    types.SafetySetting(
                        category="HARM_CATEGORY_HATE_SPEECH",
                        threshold="BLOCK_NONE"
                    ),
                    types.SafetySetting(
                        category="HARM_CATEGORY_DANGEROUS_CONTENT",
                        threshold="BLOCK_NONE"
                    ),
                    types.SafetySetting(
                        category="HARM_CATEGORY_SEXUALLY_EXPLICIT",
                        threshold="BLOCK_NONE"
                    ),
                    types.SafetySetting(
                        category="HARM_CATEGORY_HARASSMENT",
                        threshold="BLOCK_NONE"
                    )
                ]

            config = types.GenerateContentConfig(
                thinking_config=thinking_config,
                response_mime_type=response_mime_type,
                safety_settings=safety_settings
            )

        return self.client.models.generate_content(
            model=self.model_name,
            contents=contents,
            config=config
        )

    def embed_content(self, contents, title: str = None) -> List[float]:
        """
        Generate embeddings for content.
        Uses 'text-embedding-004' by default as it's the latest stable.
        """
        embedding_model = "text-embedding-004"
        
        try:
             # Support singular or batch. For now assume singular text.
             result = self.client.models.embed_content(
                 model=embedding_model,
                 contents=contents,
                 config=types.EmbedContentConfig(title=title) if title else None
             )
             return list(result.embeddings[0].values)
        except Exception as e:
            print(f"Embedding failed: {e}")
            return []

class LLMFactory:
    """
    Factory for creating UnifiedGeminiModel instances.
    Auto-detects best available provider (AI Studio > Vertex) if not strictly set.
    """
    @staticmethod
    def get_model(model_name: str = "gemini-1.5-flash", region: str = None) -> UnifiedGeminiModel:
        """
        Get an LLM instance. 
        Defaults to 'gemini-1.5-flash' for higher rate limits and speed.
        """
        # Fallback/Auto-detect logic requested by user
        provider = os.getenv("LLM_PROVIDER", "auto").lower()
        api_key = os.getenv("GOOGLE_API_KEY")
        project_id = os.getenv("GOOGLE_CLOUD_PROJECT")
        
        client = None
        
        # Define connection strategies
        def try_aistudio():
            if not api_key:
                print("LLMFactory: Skipping AI Studio (No API Key).")
                return None
            print(f"LLMFactory: Connecting to AI Studio with model {model_name}...")
            return genai.Client(api_key=api_key, http_options={'api_version': 'v1alpha'})

        def try_vertex():
            if not project_id:
                print("LLMFactory: Skipping Vertex AI (No Project ID).")
                return None
            
            # Force 'global' region for known Gemini 3 models on Vertex
            loc = "global" if "gemini-3" in model_name else (region or os.getenv("GOOGLE_CLOUD_REGION", "us-central1"))
            print(f"LLMFactory: Connecting to Vertex AI ({loc}) with model {model_name}...")
            return genai.Client(vertexai=True, project=project_id, location=loc)

        # Determine Attempt Order based on preference
        strategies = []
        if provider == "vertex":
            strategies = [("Vertex AI", try_vertex), ("AI Studio", try_aistudio)]
        else:
            # Default to AI Studio first
            strategies = [("AI Studio", try_aistudio), ("Vertex AI", try_vertex)]
            
        # Execute Strategy Chain
        for name, strategy in strategies:
            try:
                client = strategy()
                if client:
                    print(f"LLMFactory: Successfully connected via {name}.")
                    break
            except Exception as e:
                print(f"LLMFactory: Failed to connect via {name}: {e}")
                print("LLMFactory: Attempting fallback...")

        if not client:
             raise ValueError("LLMFactory: Could not connect to either AI Studio or Vertex AI. Check your keys and configuration.")
            
        return UnifiedGeminiModel(client, model_name)
