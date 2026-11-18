"""CWP 5.0 · paquetes .cwpkg: formato, firma, vista previa, instalación, merge y reversión."""
from __future__ import annotations

import io
import shutil
import uuid
import zipfile
from pathlib import Path

import pytest
import yaml

from app.core.database import SessionLocal
from app.core.tenancy import system_scope, tenant_scope
from app.services.cwpkg.archive import PackageError, build_package, open_package
from app.services.org_package_loader import slugify

KITS = Path(__file__).resolve().parents[2] / "paquetes"
KIT = KITS / "fincas"

pytestmark = pytest.mark.skipif(not (KIT / "paquete").is_dir(), reason="sin kits de organización en paquetes/")


def _pkg_dir(tmp: Path, version: str, slug: str, *, mission_patch: dict | None = None) -> Path:
    root = tmp / f"pkg-{version}"
    for d in ("admin", "ventas"):
        dest = root / "departamentos" / d
        dest.mkdir(parents=True)
        shutil.copy2(KIT / "config.yaml", dest / "config.yaml")
        shutil.copy2(KIT / "triggers.yaml", dest / "triggers.yaml")
        shutil.copytree(KIT / "paquete", dest / "paquete", ignore=shutil.ignore_patterns("*.py", "__pycache__"))
    for (dept, fname), text in (mission_patch or {}).items():
        # el prompt sale del bloque de código de la sección «System prompt»: se añade una línea dentro
        p = root / "departamentos" / dept / "paquete" / "01-agentes" / fname
        body = p.read_text(encoding="utf-8")
        i = body.index("## System prompt")
        j = body.index("```", i)
        k = body.index("\n", j) + 1
        p.write_text(body[:k] + text + "\n" + body[k:], encoding="utf-8")
    (root / "conocimiento" / "empresa").mkdir(parents=True)
    (root / "conocimiento" / "empresa" / "README.md").write_text("# Políticas comunes\n\nTodo el grupo.\n",
                                                               encoding="utf-8")
    (root / "marca").mkdir()
    (root / "marca" / "logo.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 8 8"><rect width="8" height="8"/></svg>',
        encoding="utf-8")
    manifest = {
        "formato": "cwpkg/1",
        "paquete": {"id": "cw.test-fincas", "nombre": "Prueba", "version": version, "tipo": "empresa"},
        "empresa": {"slug": slug, "nombre": "Empresa de prueba", "logo": "marca/logo.svg", "color": "#112233"},
        "departamentos": [
            {"slug": "admin", "nombre": "Administración", "color": "#AA0000", "rotulo": "ADMIN",
             "kit": "departamentos/admin"},
            {"slug": "ventas", "nombre": "Ventas", "color": "#00AA00", "rotulo": "VENTAS",
             "kit": "departamentos/ventas"},
        ],
        "conocimiento_general": "conocimiento",
    }
    (root / "manifest.yaml").write_text(yaml.safe_dump(manifest, allow_unicode=True), encoding="utf-8")
    return root


@pytest.fixture()
def db():
    s = SessionLocal()
    try:
        yield s
    finally:
        s.rollback()
        s.close()


@pytest.fixture()
def store(tmp_path, monkeypatch):
    monkeypatch.setenv("CWP_PACKAGES_STORE", str(tmp_path / "store"))
    return tmp_path


def _cleanup(db, slug: str, package_id: str = "cw.test-fincas") -> None:
    from app.models.package import PackageRelease
    from app.models.tenant import Tenant
    from app.services.tenant_service import invalidate_tenant_cache

    db.rollback()
    with system_scope():
        t = db.query(Tenant).filter(Tenant.slug == slug).first()
        if t is not None:
            db.delete(t)
        db.query(PackageRelease).filter(PackageRelease.package_id == package_id).delete()
        db.commit()
    invalidate_tenant_cache(slug)


# ─────────────────────────── formato ───────────────────────────


def test_formato_rechaza_rutas_y_codigo(tmp_path):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("../evil.md", "x")
    with pytest.raises(PackageError):
        open_package(buf.getvalue())
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("manifest.yaml", "formato: cwpkg/1\n")
        zf.writestr("bin/run.exe", "x")
    with pytest.raises(PackageError):
        open_package(buf.getvalue())


def test_firma_detecta_manipulacion(tmp_path):
    root = _pkg_dir(tmp_path, "1.0.0", "tfirma")
    data = build_package(root, signing_key="k1")
    pkg = open_package(data, signing_key="k1", require_signature=True)
    assert pkg.signed and pkg.signature_valid
    pkg.cleanup()
    # clave distinta → firma no válida
    with pytest.raises(PackageError):
        open_package(data, signing_key="otra")
    # contenido alterado tras firmar → firma no válida
    zin = zipfile.ZipFile(io.BytesIO(data))
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zout:
        for info in zin.infolist():
            content = zin.read(info)
            if info.filename.endswith("README.md") and "conocimiento" in info.filename:
                content += b"\nmanipulado"
            zout.writestr(info, content)
    with pytest.raises(PackageError):
        open_package(buf.getvalue(), signing_key="k1")
    # sin firma con la firma obligatoria
    with pytest.raises(PackageError):
        open_package(build_package(root), require_signature=True)


def test_kit_python_se_ignora(tmp_path):
    root = _pkg_dir(tmp_path, "1.0.0", "tpy")
    (root / "departamentos" / "admin" / "cwp_load.py").write_text("raise SystemExit('no')", encoding="utf-8")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        for p in root.rglob("*"):
            if p.is_file():
                zf.write(p, p.relative_to(root).as_posix())
    pkg = open_package(buf.getvalue())
    assert any("cwp_load.py" in w for w in pkg.warnings)
    assert not (pkg.root / "departamentos" / "admin" / "cwp_load.py").exists()
    pkg.cleanup()


def test_dos_departamentos_pueden_compartir_kit(tmp_path):
    from app.services.cwpkg.plan import build_company_plan

    root = _pkg_dir(tmp_path, "1.0.0", "tshared")
    manifest_path = root / "manifest.yaml"
    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    manifest["departamentos"][1]["kit"] = manifest["departamentos"][0]["kit"]
    manifest_path.write_text(yaml.safe_dump(manifest, allow_unicode=True), encoding="utf-8")
    pkg = open_package(build_package(root))
    try:
        plan = build_company_plan(pkg)
        assert len(plan.departments) == 2
        first, second = plan.departments
        for department in (first, second):
            assert department.plan.agents
            assert department.plan.skills
            assert department.plan.knowledge_areas
            assert department.plan.files
            assert all(
                area["prefix"].startswith(f"d/{department.spec.slug}/")
                for area in department.plan.knowledge_areas
            )
        assert len(first.plan.agents) == len(second.plan.agents)
        assert len(first.plan.skills) == len(second.plan.skills)
        assert len(first.plan.knowledge_areas) == len(second.plan.knowledge_areas)
    finally:
        pkg.cleanup()


def test_paquete_real_2bajocero_compartido_y_marcas_departamentales():
    from app.services.cwpkg.plan import build_company_plan

    pkg = open_package(build_package(KITS / "2bajocero"))
    try:
        company_plan = build_company_plan(pkg)

        def frontmatter(text):
            if not text.startswith("---\n"):
                return {}
            return yaml.safe_load(text.split("---", 2)[1]) or {}

        assert [department.spec.slug for department in company_plan.departments] == [
            "pymes",
            "bienestar",
            "buceo",
            "empleo",
            "ahorro",
            "ia",
        ]

        kit = pkg.path(company_plan.departments[0].spec.kit)
        kit_agent_count = len(list((kit / "paquete" / "01-agentes").glob("*.md")))
        referencias_kb = set()
        for path in (kit / "paquete" / "01-agentes").glob("*.md"):
            referencias_kb.update(
                identifier
                for identifier in frontmatter(path.read_text(encoding="utf-8")).get("conocimiento", [])
                if isinstance(identifier, str) and identifier.startswith("KB-")
            )
        assert kit_agent_count == 13
        assert all(
            len(department.plan.agents) == kit_agent_count
            for department in company_plan.departments
        )

        nombres = {
            "pymes": "Pymetódica",
            "bienestar": "Pausa Útil",
            "buceo": "Subacuático",
            "empleo": "Empleo Público Claro",
            "ahorro": "Gasto Bajo Cero",
            "ia": "Cognition Workers",
        }
        for department in company_plan.departments:
            slug = department.spec.slug
            prefijo = f"d/{slug}/"
            assert department.plan.files
            assert all(file["path"].startswith(prefijo) for file in department.plan.files)
            planned_files = {file["path"]: file["content"] for file in department.plan.files}
            planned_kb_ids = {
                metadata["id"]
                for metadata in (frontmatter(content) for content in planned_files.values())
                if isinstance(metadata.get("id"), str) and metadata["id"].startswith("KB-")
            }
            faltan_kb = sorted(referencias_kb - planned_kb_ids)
            assert not faltan_kb, f"IDs KB sin documento planificado para {slug}: {faltan_kb}"
            assert f"{prefijo}organizacion/01-empresa.md" in planned_files
            assert f"{prefijo}conocimiento/14-referentes.md" in planned_files

            marcas = [file for file in department.plan.files if file["path"].endswith("/marca.md")]
            assert [file["path"] for file in marcas] == [
                f"d/{slug}/organizacion/marca.md"
            ]
            assert f"- Nombre: {nombres[slug]}" in marcas[0]["content"]
            assert all(
                "Subacuático" not in agent["mission"] and "subacuatico.com" not in agent["mission"]
                for agent in department.plan.agents
            )
            vigia = next(agent for agent in department.plan.agents if agent["id"] == "DW-12")
            assert "sk-vigilar-tendencias" in vigia["skills"]

            raiz = slugify(nombres[slug])
            assert {area["path"].split("/", 1)[0] for area in department.plan.skill_areas} == {raiz}
            assert all(skill["area_path"].startswith(f"{raiz}/") for skill in department.plan.skills)
            ideacion = {skill["id"]: skill for skill in department.plan.skills
                        if skill["id"] in {"SK-INVESTIGAR-TEMAS", "SK-PUNTUAR-IDEA", "SK-MANTENER-BACKLOG",
                                           "SK-VIGILAR-TENDENCIAS"}}
            assert len(ideacion) == 4
            assert all(nombres[slug] in skill["summary"] for skill in ideacion.values())
            catalogo = [file["content"] for file in department.plan.files
                        if file["path"].endswith("/SK-INVESTIGAR-TEMAS.md")]
            assert catalogo and all(f"· {nombres[slug]}" in content for content in catalogo)
            if slug != "buceo":
                textos = " ".join(" ".join(s["flujo"]) + " ".join(s["reglas"]) for s in ideacion.values()).lower()
                assert "scuba" not in textos and "buceo" not in textos

            for other in company_plan.departments:
                if other.spec.slug != slug:
                    assert not any(
                        file["path"] == f"d/{slug}/organizacion/marca.md"
                        for file in other.plan.files
                    )

        seguridad_por_slug = {}
        for department in company_plan.departments:
            slug = department.spec.slug
            seguridad_por_slug[slug] = next(
                file["content"] for file in department.plan.files
                if file["path"] == f"d/{slug}/conocimiento/06-seguridad-etica-buceo.md"
            )
        flujo_empleo = next(s for s in company_plan.departments[3].plan.skills if s["id"] == "SK-INVESTIGAR-TEMAS")
        assert any("boe.es/rss" in paso for paso in flujo_empleo["flujo"])
        assert "contener la respiración con escafandra" in seguridad_por_slug["buceo"]
        assert "gestoría" in seguridad_por_slug["pymes"]
        assert "buceo" not in seguridad_por_slug["pymes"].lower()
        assert "024" in seguridad_por_slug["bienestar"]
        for slug, referencia in {"empleo": "BOE", "ahorro": "CNMV", "ia": "RGPD"}.items():
            assert referencia in seguridad_por_slug[slug]
            assert "buceo" not in seguridad_por_slug[slug].lower()
    finally:
        pkg.cleanup()


def test_skill_propia_debe_sustituir_una_skill_del_kit(tmp_path):
    from app.services.cwpkg.plan import build_company_plan

    root = tmp_path / "2bajocero"
    shutil.copytree(KITS / "2bajocero", root)
    (root / "conocimiento_departamentos" / "pymes" / "skills" / "SK-NO-EXISTE.md").write_text(
        "---\nid: SK-NO-EXISTE\ntipo: skill\nnombre: Inventada\n---\n\n# Inventada\n", encoding="utf-8")
    pkg = open_package(build_package(root))
    try:
        with pytest.raises(PackageError, match="no sustituye a ninguna skill del kit"):
            build_company_plan(pkg)
    finally:
        pkg.cleanup()


def test_conocimiento_propio_anade_y_sustituye_ficheros(tmp_path):
    from app.services.cwpkg.plan import build_company_plan

    root = _pkg_dir(tmp_path, "1.0.0", "toverlay")
    initial = open_package(build_package(root))
    try:
        initial_plan = build_company_plan(initial)
        existing = next(
            file for file in initial_plan.departments[0].plan.files
            if file["path"].startswith("d/admin/")
        )
    finally:
        initial.cleanup()
    parts = existing["path"].split("/", 3)
    area_key, relative = parts[2], parts[3]
    overlay = root / "conocimiento" / "admin" / area_key
    (overlay / Path(relative).parent).mkdir(parents=True, exist_ok=True)
    (overlay / relative).write_text("contenido sustituido\n", encoding="utf-8")
    (overlay / "solo-departamento.md").write_text("solo A\n", encoding="utf-8")
    manifest_path = root / "manifest.yaml"
    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    manifest["departamentos"][0]["knowledge"] = "conocimiento/admin"
    manifest_path.write_text(yaml.safe_dump(manifest, allow_unicode=True), encoding="utf-8")

    pkg = open_package(build_package(root))
    try:
        plan = build_company_plan(pkg)
        a_files = {file["path"]: file["content"] for file in plan.departments[0].plan.files}
        b_files = {file["path"]: file["content"] for file in plan.departments[1].plan.files}
        replaced_path = f"d/admin/{area_key}/{relative}"
        added_path = f"d/admin/{area_key}/solo-departamento.md"
        assert a_files[replaced_path] == "contenido sustituido\n"
        assert added_path in a_files and added_path not in b_files
        assert not any(
            file["content"] == "solo A\n"
            for area in plan.general_areas
            for file in area.files
        )
    finally:
        pkg.cleanup()


def test_conocimiento_propio_rechaza_area_desconocida(tmp_path):
    from app.services.cwpkg.plan import build_company_plan

    root = _pkg_dir(tmp_path, "1.0.0", "tunknown")
    unknown = root / "conocimiento-propio" / "no-existe"
    unknown.mkdir(parents=True)
    (unknown / "datos.md").write_text("contenido\n", encoding="utf-8")
    manifest_path = root / "manifest.yaml"
    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    manifest["departamentos"][0]["conocimiento"] = "conocimiento-propio"
    manifest_path.write_text(yaml.safe_dump(manifest, allow_unicode=True), encoding="utf-8")
    pkg = open_package(build_package(root))
    try:
        with pytest.raises(PackageError, match="Departamento admin: el área «no-existe» del conocimiento propio no existe en el kit"):
            build_company_plan(pkg)
    finally:
        pkg.cleanup()


def test_conocimiento_propio_debe_existir_al_abrir(tmp_path):
    root = _pkg_dir(tmp_path, "1.0.0", "tmissing")
    manifest_path = root / "manifest.yaml"
    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    manifest["departamentos"][0]["conocimiento"] = "no-encontrado"
    manifest_path.write_text(yaml.safe_dump(manifest, allow_unicode=True), encoding="utf-8")
    with pytest.raises(PackageError, match="Departamento admin: no encuentro la carpeta de conocimiento propio no-encontrado"):
        open_package(build_package(root))


def test_conocimiento_propio_no_admite_escape_del_paquete(tmp_path):
    root = _pkg_dir(tmp_path, "1.0.0", "tescape")
    manifest_path = root / "manifest.yaml"
    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    manifest["departamentos"][0]["conocimiento"] = "../fuera"
    manifest_path.write_text(yaml.safe_dump(manifest, allow_unicode=True), encoding="utf-8")
    with pytest.raises(PackageError, match="Ruta fuera del paquete"):
        open_package(build_package(root))


# ─────────────────────────── instalación, merge y reversión ───────────────────────────


def test_instalar_empresa_virtual_merge_y_revertir(db, store):
    from app.core.tenancy import department_scope
    from app.models.agent import Agent
    from app.models.department import Department
    from app.models.knowledge_area import KnowledgeArea
    from app.models.package import PackageInstall, PackageLicense
    from app.models.tenant import Tenant
    from app.services.cwpkg import service as P

    slug = f"tp{uuid.uuid4().hex[:8]}"
    try:
        # v1: empresa nueva
        r1, _, created = P.upload_release(db, build_package(_pkg_dir(store, "1.0.0", slug)))
        db.commit()
        assert created
        again, _, created2 = P.upload_release(db, build_package(_pkg_dir(store / "b", "1.0.0", slug)))
        assert not created2 and again.id == r1.id  # idempotente
        pv = P.preview(db, str(r1.id))
        assert pv["empresa_nueva"] is True
        assert pv["resumen"]["acciones"].get("nuevo", 0) > 20
        res = P.install(db, str(r1.id), installer_email="admin@cognitionworkers.com", agents_active=True)
        assert res["instalacion"]["estado"] == "aplicado"

        with system_scope():
            t = db.query(Tenant).filter(Tenant.slug == slug).first()
            assert t.logo and t.logo.startswith("data:image/svg+xml") and t.brand_color == "#112233"
            depts = {d.slug: d for d in db.query(Department).filter(Department.tenant_id == t.id).all()}
            assert set(depts) == {"admin", "ventas"}  # el «General» vacío pasa a ser el primero
            assert depts["admin"].is_default and depts["ventas"].color == "#00AA00"
            assert db.query(PackageLicense).filter(PackageLicense.tenant_id == t.id).count() == 1
        tid = str(t.id)
        admin_id, ventas_id = str(depts["admin"].id), str(depts["ventas"].id)

        with tenant_scope(tid):
            with department_scope(admin_id):
                agents_a = db.query(Agent).all()
                areas_a = db.query(KnowledgeArea).all()
                assert len(agents_a) == 10
                assert {str(a.department_id) for a in agents_a} == {admin_id}
                general = [a for a in areas_a if a.department_id is None]
                own = [a for a in areas_a if a.department_id is not None]
                assert general and own
                assert all(a.path_prefix.startswith("d/admin/") for a in own)
                # los agentes leen el conocimiento general
                ag = agents_a[0]
                assert any(g.area_id == general[0].id for g in ag.knowledge_grants)
            with department_scope(ventas_id):
                agents_v = db.query(Agent).all()
                areas_v = db.query(KnowledgeArea).all()
                assert len(agents_v) == 10
                assert {a.slug for a in agents_v} == {a.slug for a in agents_a}  # mismos slugs, sin chocar
                assert not any(str(a.department_id) == admin_id for a in areas_v)
                assert {a.slug for a in areas_v if a.department_id is None} == {g.slug for g in general}
            db.rollback()

            # el cliente personaliza un agente del departamento admin
            with department_scope(admin_id):
                custom = db.query(Agent).filter(Agent.slug == agents_a[0].slug).first()
                custom.mission = "Misión personalizada por el cliente"
                custom_slug = custom.slug
                other_slug = sorted(a.slug for a in agents_a if a.slug != custom_slug)[0]
                db.commit()

        # v1.1: el paquete cambia el agente personalizado y otro
        from app.services.org_package_loader import slugify

        files = list((KIT / "paquete" / "01-agentes").glob("*.md"))
        fname_custom = next(p.name for p in files if slugify(p.stem)[:80] == custom_slug)
        fname_other = next(p.name for p in files if slugify(p.stem)[:80] == other_slug)
        root2 = _pkg_dir(store / "v2", "1.1.0", slug, mission_patch={
            ("admin", fname_custom): "NOVEDAD 1.1 personalizado",
            ("admin", fname_other): "NOVEDAD 1.1 otro",
        })
        r2, _, _ = P.upload_release(db, build_package(root2))
        db.commit()
        pv2 = P.preview(db, str(r2.id))
        assert pv2["empresa_nueva"] is False and pv2["version_instalada"] == "1.0.0"
        by_key = {i["clave"]: i["accion"] for i in pv2["elementos"]}
        assert by_key[f"agente:admin:{custom_slug}"] == "conflicto"
        assert by_key[f"agente:admin:{other_slug}"] == "actualizar"
        assert by_key[f"agente:ventas:{other_slug}"] == "sin_cambios"
        P.install(db, str(r2.id), installer_email="admin@cognitionworkers.com")

        with tenant_scope(tid), department_scope(admin_id):
            db.expire_all()
            assert db.query(Agent).filter(Agent.slug == custom_slug).one().mission == "Misión personalizada por el cliente"
            assert "NOVEDAD 1.1 otro" in db.query(Agent).filter(Agent.slug == other_slug).one().mission
        db.rollback()

        # revertir la 1.1 deja el agente como estaba
        with system_scope():
            inst2 = (db.query(PackageInstall).filter(PackageInstall.tenant_id == tid, PackageInstall.version == "1.1.0")
                     .one())
            inst1 = (db.query(PackageInstall).filter(PackageInstall.tenant_id == tid, PackageInstall.version == "1.0.0")
                     .one())
        with pytest.raises(PackageError):
            P.rollback(db, str(inst1.id))  # antes hay que revertir la posterior
        out = P.rollback(db, str(inst2.id))
        assert out["resultado"]["restaurados"] >= 1
        with tenant_scope(tid), department_scope(admin_id):
            db.expire_all()
            assert "NOVEDAD 1.1 otro" not in db.query(Agent).filter(Agent.slug == other_slug).one().mission
        db.rollback()
        # y revertir la 1.0 deja la empresa sin lo instalado
        P.rollback(db, str(inst1.id))
        with tenant_scope(tid), department_scope(None):
            db.expire_all()
            assert db.query(Agent).count() == 0
        db.rollback()
    finally:
        _cleanup(db, slug)


def test_api_superadmin_paquetes(store):
    from fastapi.testclient import TestClient

    from app.main import app
    from tests.test_departamentos import _login_superadmin

    slug = f"tq{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        c = TestClient(app)
        h = _login_superadmin(c)
        data = build_package(_pkg_dir(store, "1.0.0", slug))
        r = c.post("/api/superadmin/paquetes", files={"fichero": ("p.cwpkg", data, "application/zip")}, headers=h)
        assert r.status_code == 201, r.text
        rid = r.json()["paquete"]["id"]
        assert any(p["id"] == rid for p in c.get("/api/superadmin/paquetes", headers=h).json())
        r = c.post(f"/api/superadmin/paquetes/{rid}/vista-previa", json={}, headers=h)
        assert r.status_code == 200 and r.json()["empresa_nueva"] is True
        r = c.post(f"/api/superadmin/paquetes/{rid}/instalar", json={}, headers=h)
        assert r.status_code == 400  # falta confirmar
        r = c.post(f"/api/superadmin/paquetes/{rid}/instalar", json={"confirmar": True}, headers=h)
        assert r.status_code == 200, r.text
        assert c.get(f"/api/superadmin/paquetes/instalaciones?empresa={slug}", headers=h).json()
        assert any(m["slug"] for m in c.get("/api/superadmin/mcp-catalogo", headers=h).json())
        bad = c.post("/api/superadmin/paquetes", files={"fichero": ("x.cwpkg", b"no-zip", "application/zip")},
                     headers=h)
        assert bad.status_code == 400
    finally:
        _cleanup(db, slug)
        db.close()
