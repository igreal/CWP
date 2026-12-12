"""Permisos por pantalla de la consola CWP (VIEW_PAGE_* / EDIT_PAGE_*)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import FrozenSet, Iterable, List, Sequence, Tuple

PageSectionId = str

VIEW_PLATFORM_USERS = "VIEW_PLATFORM_USERS"
EDIT_PLATFORM_USERS = "EDIT_PLATFORM_USERS"
VIEW_PLATFORM_ROLES = "VIEW_PLATFORM_ROLES"
EDIT_PLATFORM_ROLES = "EDIT_PLATFORM_ROLES"


@dataclass(frozen=True)
class PagePermissionDef:
    view_id: str
    section: PageSectionId
    label_key: str
    assignable: bool = True


def view_id_to_slug(view_id: str) -> str:
    return view_id.replace("-", "_").upper()


def page_view_permission_name(view_id: str) -> str:
    return f"VIEW_PAGE_{view_id_to_slug(view_id)}"


def page_edit_permission_name(view_id: str) -> str:
    return f"EDIT_PAGE_{view_id_to_slug(view_id)}"


def _page(view_id: str, section: PageSectionId, label_key: str, *, assignable: bool = True) -> PagePermissionDef:
    return PagePermissionDef(view_id=view_id, section=section, label_key=label_key, assignable=assignable)


PAGE_PERMISSION_DEFS: Tuple[PagePermissionDef, ...] = (
    _page("inbox", "trabajo", "cwp.menu.inbox"),
    _page("tickets", "trabajo", "cwp.menu.tickets"),
    _page("organigrama", "organizacion", "cwp.menu.organigrama"),
    _page("procesos", "organizacion", "cwp.menu.procesos"),
    _page("descubrimiento", "transformacion", "cwp.menu.descubrimiento"),
    _page("transformacion", "transformacion", "cwp.menu.transformacion"),
    _page("dashboard", "supervision", "cwp.menu.dashboard"),
    _page("ciclo-vida", "supervision", "cwp.menu.ciclo-vida"),
    _page("auditoria", "supervision", "cwp.menu.auditoria"),
    _page("mensajeria", "supervision", "cwp.menu.mensajeria"),
    _page("agentes", "plataforma", "cwp.menu.agentes"),
    _page("capacidades", "plataforma", "cwp.menu.capacidades"),
    _page("mcps", "plataforma", "cwp.menu.mcps"),
    _page("conocimiento", "plataforma", "cwp.menu.conocimiento"),
    _page("usuarios", "sistema", "cwp.menu.usuarios"),
    _page("gobierno", "sistema", "cwp.menu.gobierno"),
    _page("config", "sistema", "cwp.menu.config"),
)

PAGE_SECTION_ORDER: Tuple[PageSectionId, ...] = (
    "trabajo",
    "organizacion",
    "transformacion",
    "supervision",
    "plataforma",
    "sistema",
)

PAGE_DEF_BY_VIEW_ID = {p.view_id: p for p in PAGE_PERMISSION_DEFS}
ASSIGNABLE_PAGE_DEFS = tuple(p for p in PAGE_PERMISSION_DEFS if p.assignable)

ASSIGNABLE_PAGE_VIEW_PERMISSION_NAMES: Tuple[str, ...] = tuple(
    page_view_permission_name(p.view_id) for p in ASSIGNABLE_PAGE_DEFS
)

LEGACY_PLATFORM_PERMISSION_NAMES: FrozenSet[str] = frozenset(
    {
        VIEW_PLATFORM_USERS,
        EDIT_PLATFORM_USERS,
        VIEW_PLATFORM_ROLES,
        EDIT_PLATFORM_ROLES,
    }
)


def page_permission_description(view_id: str, edit: bool) -> str:
    action = "Editar" if edit else "Ver"
    return f"{action} página: {view_id}"


def build_page_permissions_seed() -> List[dict]:
    rows: List[dict] = []
    for page in PAGE_PERMISSION_DEFS:
        rows.append(
            {
                "name": page_view_permission_name(page.view_id),
                "description": page_permission_description(page.view_id, edit=False),
            }
        )
        rows.append(
            {
                "name": page_edit_permission_name(page.view_id),
                "description": page_permission_description(page.view_id, edit=True),
            }
        )
    return rows


def with_implied_view_permissions(names: Iterable[str]) -> set[str]:
    out = set(names)
    for name in list(out):
        if name.startswith("EDIT_"):
            out.add(f"VIEW_{name[5:]}")
    return out


def expand_page_permission_names(names: set[str]) -> set[str]:
    out = with_implied_view_permissions(names)
    for page in PAGE_PERMISSION_DEFS:
        view_name = page_view_permission_name(page.view_id)
        edit_name = page_edit_permission_name(page.view_id)
        if view_name in names or edit_name in names:
            if page.view_id == "usuarios":
                out.update({VIEW_PLATFORM_USERS, EDIT_PLATFORM_USERS})
            if page.view_id == "config":
                out.update({VIEW_PLATFORM_ROLES, EDIT_PLATFORM_ROLES})
    return out


def tabs_from_page_permission_names(names: set[str]) -> List[str]:
    tabs: List[str] = []
    seen: set[str] = set()
    for page in PAGE_PERMISSION_DEFS:
        view_name = page_view_permission_name(page.view_id)
        edit_name = page_edit_permission_name(page.view_id)
        if view_name in names or edit_name in names:
            if page.view_id not in seen:
                seen.add(page.view_id)
                tabs.append(page.view_id)
    return tabs


def role_has_page_access(names: set[str], view_id: str) -> bool:
    from app.core.cwp_permissions import role_has_any_permission

    expanded = expand_page_permission_names(names)
    page = PAGE_DEF_BY_VIEW_ID.get(view_id)
    if not page:
        return False
    view_name = page_view_permission_name(view_id)
    edit_name = page_edit_permission_name(view_id)
    if view_name in names or edit_name in names:
        return True
    if view_id == "usuarios" and role_has_any_permission(expanded, [VIEW_PLATFORM_USERS]):
        return True
    return False


def role_has_page_edit(names: set[str], view_id: str) -> bool:
    expanded = expand_page_permission_names(names)
    page = PAGE_DEF_BY_VIEW_ID.get(view_id)
    if not page:
        return False
    edit_name = page_edit_permission_name(view_id)
    if edit_name in names:
        return True
    if view_id == "usuarios" and EDIT_PLATFORM_USERS in expanded:
        return True
    return False


def iter_assignable_page_pairs() -> Iterable[Tuple[str, str]]:
    for page in ASSIGNABLE_PAGE_DEFS:
        yield page_view_permission_name(page.view_id), page_edit_permission_name(page.view_id)
