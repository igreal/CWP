from pydantic import BaseModel, Field


class RoleMcpToolItem(BaseModel):
    id: str
    name: str
    description: str | None = None
    allowed: bool
    governance: str = ""


class RoleMcpGrantItem(BaseModel):
    mcp_server_id: str
    mcp_server_slug: str
    mcp_server_name: str
    access_level: str
    tools: list[RoleMcpToolItem]


class RoleMcpGrantsOut(BaseModel):
    role_id: str
    role_name: str
    admin_bypass: bool = False
    items: list[RoleMcpGrantItem]


class RoleMcpGrantUpdate(BaseModel):
    mcp_server_id: str
    access_level: str = Field(..., pattern="^(none|all|full|custom)$")
    tool_ids: list[str] = Field(default_factory=list)


class RoleMcpGrantsUpdate(BaseModel):
    grants: list[RoleMcpGrantUpdate]
