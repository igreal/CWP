"""Esquemas de la base de conocimiento (áreas, grants y ficheros en Blob)."""
from typing import List, Optional

from pydantic import BaseModel


class KnowledgeAreaOut(BaseModel):
    slug: str
    name: str
    path_prefix: str
    description: Optional[str] = None
    my_level: Optional[str] = None  # read | write | None (sin acceso; solo gestión)
    updated_at: Optional[str] = None
    general: bool = False  # CWP 5.0: conocimiento general de la empresa
    department_id: Optional[str] = None


class KnowledgeAreaCreate(BaseModel):
    slug: str
    name: str
    description: Optional[str] = None
    general: bool = False  # CWP 5.0: solo el administrador de la empresa crea conocimiento general


class KnowledgeAreaUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None


class KnowledgeEntryOut(BaseModel):
    path: str
    name: str
    is_folder: bool
    size_bytes: Optional[int] = None
    updated_at: Optional[str] = None


class KnowledgeTreeOut(BaseModel):
    path: str
    can_write: bool = False
    entries: List[KnowledgeEntryOut] = []


class KnowledgeFileOut(BaseModel):
    path: str
    is_text: bool
    content: Optional[str] = None
    size_bytes: int
    can_write: bool = False


class KnowledgeFileWrite(BaseModel):
    path: str
    content: str


class RoleKnowledgeGrantItem(BaseModel):
    area_slug: str
    area_name: str
    access_level: str  # none | read | write


class RoleKnowledgeGrantsOut(BaseModel):
    role_id: str
    role_name: str
    admin_bypass: bool
    items: List[RoleKnowledgeGrantItem] = []


class RoleKnowledgeGrantUpdateItem(BaseModel):
    area_slug: str
    access_level: str


class RoleKnowledgeGrantsUpdate(BaseModel):
    grants: List[RoleKnowledgeGrantUpdateItem] = []


class AgentKnowledgeGrantOut(BaseModel):
    area_slug: str
    area_name: str
    access_level: str  # none | read | write


class AgentKnowledgeGrantUpdate(BaseModel):
    area_slug: str
    access_level: str
