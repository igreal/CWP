#!/usr/bin/env python3
"""MCP Odoo · ERP/CRM de la empresa (Community/Enterprise por XML-RPC).

Una empresa CWP = una empresa Odoo: la conexión sale de ``cwp_ctx.odoo``
(url, db, usuario, api_key, company_id), que el backend inyecta desde
``tenant_integrations`` (provider=odoo). Sin contexto usa variables de
entorno ODOO_URL/ODOO_DB/ODOO_USER/ODOO_PASSWORD/ODOO_COMPANY_ID.

Módulos cubiertos: contactos/clientes/proveedores, productos, ventas
(ofertas→pedidos), facturación y contabilidad, CRM, compras y email marketing.
"""
from __future__ import annotations

import json
import os
import sys
import xmlrpc.client
from pathlib import Path
from typing import Any, Optional

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mcp.server.fastmcp import FastMCP
from shared.tenant_ctx import section, tenant_tool

mcp = FastMCP("Odoo", host=os.getenv("MCP_HOST", "0.0.0.0"), port=int(os.getenv("MCP_ODOO_PORT", "8125")))

MAX_FILAS = int(os.getenv("ODOO_MAX_FILAS", "50"))


def _json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


# ─────────────────────────── conexión ───────────────────────────

def _cfg() -> dict[str, Any]:
    sec = section("odoo") or {}
    return {
        "url": (sec.get("url") or os.getenv("ODOO_URL", "http://odoo:8069")).rstrip("/"),
        "db": sec.get("db") or os.getenv("ODOO_DB", "odoo"),
        "user": sec.get("usuario") or os.getenv("ODOO_USER", "admin"),
        "key": sec.get("api_key") or os.getenv("ODOO_PASSWORD", "admin"),
        "company_id": sec.get("company_id") or (int(os.getenv("ODOO_COMPANY_ID", "0")) or None),
    }


def _uid() -> tuple[int, dict[str, Any]]:
    c = _cfg()
    try:
        common = xmlrpc.client.ServerProxy(f"{c['url']}/xmlrpc/2/common", allow_none=True)
        uid = common.authenticate(c["db"], c["user"], c["key"], {})
    except Exception as exc:  # noqa: BLE001
        raise RuntimeError(f"No se pudo autenticar en Odoo ({c['url']}): {exc}") from exc
    if not uid:
        raise RuntimeError(f"Credenciales rechazadas por Odoo (db={c['db']}, user={c['user']})")
    return uid, c


def _call(model: str, method: str, *args: Any, **kwargs: Any) -> Any:
    uid, c = _uid()
    obj = xmlrpc.client.ServerProxy(f"{c['url']}/xmlrpc/2/object", allow_none=True)
    return obj.execute_kw(c["db"], uid, c["key"], model, method, list(args), kwargs)


def _search_read(model: str, domain: list, fields: list[str], limit: int = MAX_FILAS,
                 order: str = "id desc") -> list[dict[str, Any]]:
    rows = _call(model, "search_read", domain, fields=fields, limit=limit, order=order)
    cid = _cfg().get("company_id")
    if cid:
        rows = [r for r in rows if r.get("company_id") in (cid, [cid, _empresa_nombre(cid)])
                or not r.get("company_id")]
    return rows


def _empresa_nombre(cid: int) -> str:
    try:
        r = _call("res.company", "read", [cid], ["name"])
        return r[0]["name"] if r else ""
    except Exception:  # noqa: BLE001
        return ""


def _dominio_empresa(domain: list) -> list:
    cid = _cfg().get("company_id")
    if cid:
        return [["company_id", "in", [cid, False]]] + domain
    return domain


# ─────────────────────────── estado y utilidades ───────────────────────────


@mcp.tool()
@tenant_tool
def odoo_estado() -> str:
    """Comprueba la conexión con Odoo: versión, BD, usuario y empresa."""
    c = _cfg()
    try:
        common = xmlrpc.client.ServerProxy(f"{c['url']}/xmlrpc/2/common", allow_none=True)
        version = common.version()
    except Exception as exc:  # noqa: BLE001
        return _json({"ok": False, "error": f"Sin conexión a {c['url']}: {exc}"})
    try:
        uid, _ = _uid()
        me = _call("res.users", "read", [uid], ["name", "login", "company_id", "company_ids"])
        out = {"ok": True, "version": version.get("server_version"), "db": c["db"],
               "usuario": me[0], "company_id": c.get("company_id")}
    except Exception as exc:  # noqa: BLE001
        out = {"ok": False, "version": version.get("server_version"), "error": str(exc)}
    return _json(out)


@mcp.tool()
@tenant_tool
def odoo_consultar(modelo: str, dominio: str = "[]", campos: str = "", limite: int = 20) -> str:
    """Consulta genérica (solo lectura) sobre cualquier modelo de Odoo.

    modelo: «res.partner», «sale.order», «account.move»…
    dominio: JSON de dominio Odoo, p. ej. [["is_company","=",true]]
    campos: JSON de campos, p. ej. ["id","name","email"] (vacío = los de la vista)
    """
    dom = json.loads(dominio or "[]")
    flds = json.loads(campos) if campos else []
    rows = _search_read(modelo, _dominio_empresa(dom), flds, limite)
    return _json({"modelo": modelo, "filas": len(rows), "datos": rows})


# ─────────────────────────── contactos / clientes / proveedores ───────────────────────────

_PARTNER_FIELDS = ["id", "name", "email", "phone", "is_company", "customer_rank",
                   "supplier_rank", "vat", "street", "city", "country_id", "company_id"]


@mcp.tool()
@tenant_tool
def odoo_buscar_contactos(texto: str = "", tipo: str = "todos", limite: int = 20) -> str:
    """Busca contactos por nombre/email. tipo: todos | clientes | proveedores | empresas | personas."""
    dom = [["name", "ilike", texto]] if texto else []
    if texto and "@" in texto:
        dom = ["|", ["email", "ilike", texto], ["name", "ilike", texto]]
    if tipo == "clientes":
        dom.append(["customer_rank", ">", 0])
    elif tipo == "proveedores":
        dom.append(["supplier_rank", ">", 0])
    elif tipo == "empresas":
        dom.append(["is_company", "=", True])
    elif tipo == "personas":
        dom.append(["is_company", "=", False])
    return _json(_search_read("res.partner", _dominio_empresa(dom), _PARTNER_FIELDS, limite))


@mcp.tool()
@tenant_tool
def odoo_crear_contacto(nombre: str, email: str = "", telefono: str = "", nif: str = "",
                        es_empresa: bool = False, cliente: bool = True, proveedor: bool = False,
                        direccion: str = "", ciudad: str = "") -> str:
    """Crea un contacto en Odoo (cliente, proveedor o contacto simple)."""
    vals: dict[str, Any] = {"name": nombre, "is_company": es_empresa}
    if email: vals["email"] = email
    if telefono: vals["phone"] = telefono
    if nif: vals["vat"] = nif
    if cliente: vals["customer_rank"] = 1
    if proveedor: vals["supplier_rank"] = 1
    if direccion: vals["street"] = direccion
    if ciudad: vals["city"] = ciudad
    cid = _cfg().get("company_id")
    if cid: vals["company_id"] = cid
    pid = _call("res.partner", "create", vals)
    return _json({"ok": True, "id": pid, "nombre": nombre})


# ─────────────────────────── productos ───────────────────────────


@mcp.tool()
@tenant_tool
def odoo_buscar_productos(texto: str = "", limite: int = 20) -> str:
    """Busca productos/servicios por nombre o referencia."""
    dom = [["|", ["name", "ilike", texto], ["default_code", "ilike", texto]]] if texto else []
    return _json(_search_read("product.product", _dominio_empresa(dom),
                              ["id", "name", "default_code", "list_price", "type", "uom_id"], limite))


@mcp.tool()
@tenant_tool
def odoo_crear_producto(nombre: str, precio: float = 0.0, referencia: str = "",
                        tipo: str = "service") -> str:
    """Crea un producto. tipo: service | consu (consumible) | product (almacenable)."""
    vals: dict[str, Any] = {"name": nombre, "list_price": precio, "type": tipo}
    if referencia: vals["default_code"] = referencia
    pid = _call("product.product", "create", vals)
    return _json({"ok": True, "id": pid, "nombre": nombre})


# ─────────────────────────── ventas: ofertas y pedidos ───────────────────────────

_ORDER_FIELDS = ["id", "name", "partner_id", "date_order", "amount_total", "state", "invoice_status"]


@mcp.tool()
@tenant_tool
def odoo_crear_oferta(cliente_id: int, lineas: str, referencia: str = "") -> str:
    """Crea un presupuesto/oferta de venta (sale.order en borrador).

    lineas: JSON [{producto_id, cantidad, precio?, descripcion?}] o
            [{producto: "texto libre", cantidad, precio}] sin producto existente.
    """
    items = json.loads(lineas)
    order_lines = []
    for it in items:
        vals: dict[str, Any] = {"product_uom_qty": it.get("cantidad", 1),
                                "price_unit": it.get("precio", 0)}
        if it.get("producto_id"):
            vals["product_id"] = it["producto_id"]
        else:
            vals["display_type"] = False
            vals["name"] = it.get("descripcion") or it.get("producto", "Línea")
        if it.get("descripcion"):
            vals["name"] = it["descripcion"]
        order_lines.append((0, 0, vals))
    vals: dict[str, Any] = {"partner_id": cliente_id, "order_line": order_lines}
    if referencia: vals["client_order_ref"] = referencia
    oid = _call("sale.order", "create", vals)
    return _json({"ok": True, "oferta_id": oid})


@mcp.tool()
@tenant_tool
def odoo_confirmar_pedido(oferta_id: int) -> str:
    """Confirma un presupuesto → pedido de venta firme."""
    _call("sale.order", "action_confirm", [oferta_id])
    r = _call("sale.order", "read", [oferta_id], ["name", "state", "amount_total"])
    return _json({"ok": True, "pedido": r[0] if r else oferta_id})


@mcp.tool()
@tenant_tool
def odoo_pedidos(estado: str = "", cliente_id: int = 0, limite: int = 20) -> str:
    """Lista pedidos/ofertas de venta. estado: draft|sale|done|cancel (vacío = todos)."""
    dom = []
    if estado: dom.append(["state", "=", estado])
    if cliente_id: dom.append(["partner_id", "=", cliente_id])
    return _json(_search_read("sale.order", _dominio_empresa(dom), _ORDER_FIELDS, limite))


@mcp.tool()
@tenant_tool
def odoo_pedido_detalle(pedido_id: int) -> str:
    """Detalle completo de un pedido de venta con sus líneas."""
    r = _call("sale.order", "read", [pedido_id], _ORDER_FIELDS + ["order_line", "note"])
    if not r:
        return _json({"error": f"Pedido {pedido_id} no encontrado"})
    o = r[0]
    o["lineas"] = _call("sale.order.line", "read", o["order_line"],
                        ["name", "product_uom_qty", "price_unit", "price_subtotal"])
    return _json(o)


# ─────────────────────────── facturación y contabilidad ───────────────────────────

_INV_FIELDS = ["id", "name", "partner_id", "invoice_date", "amount_total", "state",
               "payment_state", "move_type", "ref"]


@mcp.tool()
@tenant_tool
def odoo_crear_factura_venta(cliente_id: int, lineas: str, fecha: str = "", referencia: str = "") -> str:
    """Crea una factura de cliente en borrador (account.move out_invoice).

    lineas: JSON [{descripcion, cantidad, precio}] o [{producto_id, cantidad, precio}]
    """
    items = json.loads(lineas)
    inv_lines = []
    for it in items:
        v: dict[str, Any] = {"name": it.get("descripcion") or it.get("name", "Línea"),
                             "quantity": it.get("cantidad", 1),
                             "price_unit": it.get("precio", 0)}
        if it.get("producto_id"): v["product_id"] = it["producto_id"]
        inv_lines.append((0, 0, v))
    vals: dict[str, Any] = {"partner_id": cliente_id, "move_type": "out_invoice",
                            "invoice_line_ids": inv_lines}
    if fecha: vals["invoice_date"] = fecha
    if referencia: vals["ref"] = referencia
    mid = _call("account.move", "create", vals)
    return _json({"ok": True, "factura_id": mid})


@mcp.tool()
@tenant_tool
def odoo_facturas(tipo: str = "venta", estado: str = "", limite: int = 20) -> str:
    """Lista facturas. tipo: venta|compra; estado: draft|posted|cancel."""
    mt = "out_invoice" if tipo == "venta" else "in_invoice"
    dom = [["move_type", "=", mt]]
    if estado: dom.append(["state", "=", estado])
    return _json(_search_read("account.move", _dominio_empresa(dom), _INV_FIELDS, limite))


@mcp.tool()
@tenant_tool
def odoo_crear_factura_compra(proveedor_id: int, lineas: str, fecha: str = "", referencia: str = "") -> str:
    """Registra una factura de proveedor en borrador (account.move in_invoice)."""
    items = json.loads(lineas)
    inv_lines = []
    for it in items:
        v: dict[str, Any] = {"name": it.get("descripcion") or it.get("name", "Línea"),
                             "quantity": it.get("cantidad", 1),
                             "price_unit": it.get("precio", 0)}
        if it.get("producto_id"): v["product_id"] = it["producto_id"]
        if it.get("cuenta_id"): v["account_id"] = it["cuenta_id"]
        inv_lines.append((0, 0, v))
    vals: dict[str, Any] = {"partner_id": proveedor_id, "move_type": "in_invoice",
                            "invoice_line_ids": inv_lines}
    if fecha: vals["invoice_date"] = fecha
    if referencia: vals["ref"] = referencia
    mid = _call("account.move", "create", vals)
    return _json({"ok": True, "factura_id": mid})


@mcp.tool()
@tenant_tool
def odoo_contabilizar_factura(factura_id: int) -> str:
    """Contabiliza (publica) una factura en borrador — de venta o de compra."""
    _call("account.move", "action_post", [factura_id])
    r = _call("account.move", "read", [factura_id], ["name", "state", "move_type", "amount_total"])
    return _json({"ok": True, "factura": r[0] if r else factura_id})


@mcp.tool()
@tenant_tool
def odoo_factura_detalle(factura_id: int) -> str:
    """Detalle completo de una factura con líneas e impuestos."""
    r = _call("account.move", "read", [factura_id],
              _INV_FIELDS + ["invoice_line_ids", "tax_totals", "payment_state"])
    if not r:
        return _json({"error": f"Factura {factura_id} no encontrada"})
    inv = r[0]
    inv["lineas"] = _call("account.move.line", "read", inv["invoice_line_ids"],
                          ["name", "quantity", "price_unit", "price_subtotal", "account_id"])
    return _json(inv)


@mcp.tool()
@tenant_tool
def odoo_asientos(limite: int = 20) -> str:
    """Últimos asientos contables publicados (journal entries)."""
    return _json(_search_read("account.move", _dominio_empresa([["state", "=", "posted"]]),
                              _INV_FIELDS + ["journal_id"], limite))


# ─────────────────────────── CRM ───────────────────────────

_LEAD_FIELDS = ["id", "name", "partner_id", "contact_name", "email_from", "phone",
                "stage_id", "expected_revenue", "probability", "user_id", "create_date"]


@mcp.tool()
@tenant_tool
def odoo_pipeline(limite: int = 30) -> str:
    """Oportunidades/leads del CRM por etapa."""
    return _json(_search_read("crm.lead", _dominio_empresa([]), _LEAD_FIELDS, limite,
                              order="expected_revenue desc"))


@mcp.tool()
@tenant_tool
def odoo_crear_oportunidad(nombre: str, contacto: str = "", email: str = "", telefono: str = "",
                           cliente_id: int = 0, ingreso: float = 0.0, etapa_id: int = 0) -> str:
    """Crea una oportunidad en el CRM."""
    vals: dict[str, Any] = {"name": nombre}
    if contacto: vals["contact_name"] = contacto
    if email: vals["email_from"] = email
    if telefono: vals["phone"] = telefono
    if cliente_id: vals["partner_id"] = cliente_id
    if ingreso: vals["expected_revenue"] = ingreso
    if etapa_id: vals["stage_id"] = etapa_id
    lid = _call("crm.lead", "create", vals)
    return _json({"ok": True, "oportunidad_id": lid})


@mcp.tool()
@tenant_tool
def odoo_mover_oportunidad(oportunidad_id: int, etapa_id: int) -> str:
    """Mueve una oportunidad a otra etapa del pipeline."""
    _call("crm.lead", "write", [oportunidad_id], {"stage_id": etapa_id})
    return _json({"ok": True, "oportunidad_id": oportunidad_id, "etapa_id": etapa_id})


# ─────────────────────────── compras ───────────────────────────


@mcp.tool()
@tenant_tool
def odoo_compras(estado: str = "", limite: int = 20) -> str:
    """Pedidos de compra. estado: draft|purchase|done|cancel."""
    dom = []
    if estado: dom.append(["state", "=", estado])
    return _json(_search_read("purchase.order", _dominio_empresa(dom),
                              ["id", "name", "partner_id", "date_order", "amount_total", "state"], limite))


@mcp.tool()
@tenant_tool
def odoo_crear_pedido_compra(proveedor_id: int, lineas: str) -> str:
    """Crea un pedido de compra. lineas: JSON [{producto_id, cantidad, precio, nombre?}]"""
    items = json.loads(lineas)
    po_lines = []
    for it in items:
        v: dict[str, Any] = {"product_qty": it.get("cantidad", 1),
                             "price_unit": it.get("precio", 0),
                             "name": it.get("nombre") or "Línea",
                             "date_planned": it.get("fecha") or __import__("datetime").datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")}
        if it.get("producto_id"): v["product_id"] = it["producto_id"]
        else: v["product_id"] = 1  # el modelo exige producto; el nombre libre cubre el caso
        po_lines.append((0, 0, v))
    pid = _call("purchase.order", "create", {"partner_id": proveedor_id, "order_line": po_lines})
    return _json({"ok": True, "pedido_compra_id": pid})


@mcp.tool()
@tenant_tool
def odoo_confirmar_compra(pedido_compra_id: int) -> str:
    """Confirma un pedido de compra (RFQ → PO)."""
    _call("purchase.order", "button_confirm", [pedido_compra_id])
    return _json({"ok": True, "pedido_compra_id": pedido_compra_id})


# ─────────────────────────── email marketing ───────────────────────────


@mcp.tool()
@tenant_tool
def odoo_crear_campana(nombre: str, asunto: str, modelo: str = "mailing.list",
                       body_html: str = "", mailing_list_id: int = 0) -> str:
    """Crea una campaña de email marketing (mailing.mailing) en borrador.

    modelo: mailing.list (lista) | crm.lead | res.partner
    """
    vals: dict[str, Any] = {"name": nombre, "subject": asunto, "mailing_model_real": modelo}
    if body_html: vals["body_html"] = body_html
    if mailing_list_id: vals["contact_list_ids"] = [(6, 0, [mailing_list_id])]
    mid = _call("mailing.mailing", "create", vals)
    return _json({"ok": True, "campana_id": mid})


@mcp.tool()
@tenant_tool
def odoo_lanzar_campana(campana_id: int) -> str:
    """Lanza/envía una campaña de email marketing."""
    _call("mailing.mailing", "action_launch", [campana_id])
    return _json({"ok": True, "campana_id": campana_id})


@mcp.tool()
@tenant_tool
def odoo_campanas(limite: int = 20) -> str:
    """Campañas de email marketing existentes con su estado."""
    return _json(_search_read("mailing.mailing", _dominio_empresa([]),
                              ["id", "name", "subject", "state", "sent_date", "mailing_model_real"], limite))


@mcp.tool()
@tenant_tool
def odoo_crear_lista_difusion(nombre: str, contactos_ids: str = "[]") -> str:
    """Crea una lista de difusión para campañas. contactos_ids: JSON [partner_id,…]"""
    vals: dict[str, Any] = {"name": nombre}
    ids = json.loads(contactos_ids or "[]")
    if ids:
        vals["contact_ids"] = [(0, 0, {"partner_id": pid}) for pid in ids]
    lid = _call("mailing.list", "create", vals)
    return _json({"ok": True, "lista_id": lid})


if __name__ == "__main__":
    mcp.run(transport="sse")
