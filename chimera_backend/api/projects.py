"""
API Router for Project endpoints.
Handles project CRUD operations.
"""

from fastapi import APIRouter, HTTPException
from typing import List, Optional
from pydantic import BaseModel

from chimera_backend.database.service import DatabaseService, ProjectModel

router = APIRouter(prefix="/projects", tags=["Projects"])
db = DatabaseService()


class ProjectCreate(BaseModel):
    name: str
    description: Optional[str] = None


class ProjectResponse(BaseModel):
    id: str
    name: str
    description: Optional[str] = None
    created_at: Optional[str] = None
    paper_count: Optional[int] = 0


@router.post("", response_model=ProjectResponse)
async def create_project(project: ProjectCreate):
    """Create a new project."""
    result = await db.create_project(project.name, project.description)
    return ProjectResponse(
        id=result.id,
        name=result.name,
        description=result.description,
        created_at=str(result.created_at) if result.created_at else None
    )


@router.get("", response_model=List[ProjectResponse])
async def list_projects():
    """List all projects."""
    projects = await db.list_projects()
    
    # Get paper count for each project
    result = []
    for p in projects:
        papers = await db.get_papers(p.id)
        result.append(ProjectResponse(
            id=p.id,
            name=p.name,
            description=p.description,
            created_at=str(p.created_at) if p.created_at else None,
            paper_count=len(papers)
        ))
    
    return result


@router.get("/{project_id}", response_model=ProjectResponse)
async def get_project(project_id: str):
    """Get a specific project."""
    project = await db.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    papers = await db.get_papers(project_id)
    return ProjectResponse(
        id=project.id,
        name=project.name,
        description=project.description,
        created_at=str(project.created_at) if project.created_at else None,
        paper_count=len(papers)
    )


@router.delete("/{project_id}")
async def delete_project(project_id: str):
    """Delete a project and all its papers/claims."""
    project = await db.get_project(project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    
    await db.delete_project(project_id)
    return {"status": "deleted", "project_id": project_id}
