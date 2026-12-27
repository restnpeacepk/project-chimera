"""
API module for multi-paper research engine.
"""

from chimera_backend.api.projects import router as projects_router
from chimera_backend.api.papers import router as papers_router
from chimera_backend.api.ingestion import router as ingestion_router
from chimera_backend.api.analysis import router as analysis_router

__all__ = ["projects_router", "papers_router", "ingestion_router", "analysis_router"]
