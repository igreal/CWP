"""Lectura y escritura mínima de ficheros dBase III/IV (.DBF), como los de ContaPlus.

Sin dependencias. Soporta los tipos C (carácter), N/F (numérico), D (fecha), L (lógico)
y omite los registros marcados como borrados. La escritura (solo dBase III) sirve para
generar los datos de demostración y para pruebas; CWP nunca escribe en los .DBF reales
de ContaPlus (los asientos entran por el fichero de enlace SUENLACE.DAT).
"""
from __future__ import annotations

import datetime as dt
import struct
from collections.abc import Iterator
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

ENCODING = "cp850"  # ContaPlus (MS-DOS/Windows) usa OEM 850


def _decode(raw: bytes, encoding: str) -> str:
    try:
        return raw.decode(encoding)
    except UnicodeDecodeError:
        return raw.decode("latin-1", "replace")


def read_fields(path: Path) -> list[dict[str, Any]]:
    with open(path, "rb") as f:
        head = f.read(32)
        header_len = struct.unpack("<H", head[8:10])[0]
        fields = []
        while f.tell() < header_len - 1:
            desc = f.read(32)
            if not desc or desc[0] == 0x0D:
                break
            name = desc[:11].split(b"\x00")[0].decode("ascii", "replace").strip().upper()
            fields.append({"name": name, "type": chr(desc[11]), "length": desc[16], "decimals": desc[17]})
    return fields


def iter_records(path: str | Path, encoding: str = ENCODING) -> Iterator[dict[str, Any]]:
    """Registros como dict {CAMPO_EN_MAYÚSCULAS: valor}. Números → Decimal; fechas → date."""
    path = Path(path)
    with open(path, "rb") as f:
        head = f.read(32)
        n_records = struct.unpack("<I", head[4:8])[0]
        header_len, record_len = struct.unpack("<HH", head[8:12])
        fields = read_fields(path)
        f.seek(header_len)
        for _ in range(n_records):
            rec = f.read(record_len)
            if len(rec) < record_len:
                break
            if rec[:1] == b"*":
                continue
            pos = 1
            out: dict[str, Any] = {}
            for fd in fields:
                raw = rec[pos: pos + fd["length"]]
                pos += fd["length"]
                t = fd["type"]
                if t == "C":
                    out[fd["name"]] = _decode(raw, encoding).rstrip()
                elif t in ("N", "F"):
                    s = raw.decode("ascii", "replace").strip().replace(",", ".")
                    try:
                        out[fd["name"]] = Decimal(s) if s and s not in ("-", ".") else Decimal(0)
                    except InvalidOperation:
                        out[fd["name"]] = Decimal(0)
                elif t == "D":
                    s = raw.decode("ascii", "replace").strip()
                    try:
                        out[fd["name"]] = dt.date(int(s[:4]), int(s[4:6]), int(s[6:8])) if len(s) == 8 else None
                    except ValueError:
                        out[fd["name"]] = None
                elif t == "L":
                    out[fd["name"]] = raw[:1] in (b"T", b"t", b"Y", b"y", b"S", b"s")
                else:
                    out[fd["name"]] = _decode(raw, encoding).strip()
            yield out


def write_dbf(path: str | Path, fields: list[tuple[str, str, int, int]], records: list[dict[str, Any]],
              encoding: str = ENCODING) -> None:
    """Escribe un dBase III. fields = [(nombre, tipo, longitud, decimales)]."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    header_len = 32 + 32 * len(fields) + 1
    record_len = 1 + sum(f[2] for f in fields)
    today = dt.date.today()
    head = struct.pack("<BBBBIHH20x", 0x03, today.year - 1900, today.month, today.day,
                       len(records), header_len, record_len)
    descs = b""
    for name, typ, length, dec in fields:
        descs += struct.pack("<11sc4xBB14x", name.upper().encode("ascii")[:11], typ.encode("ascii"), length, dec)
    body = bytearray()
    for r in records:
        body += b" "
        for name, typ, length, dec in fields:
            v = r.get(name, r.get(name.upper(), r.get(name.lower())))
            if typ == "C":
                s = ("" if v is None else str(v)).encode(encoding, "replace")[:length].ljust(length, b" ")
            elif typ in ("N", "F"):
                if v is None or v == "":
                    s = b" " * length
                else:
                    s = f"{Decimal(str(v)):.{dec}f}".encode("ascii").rjust(length, b" ")
                    if len(s) > length:
                        raise ValueError(f"{name}: {v} no cabe en {length} posiciones")
            elif typ == "D":
                s = (v.strftime("%Y%m%d") if v else "").encode("ascii").ljust(8, b" ")
            elif typ == "L":
                s = b"T" if v else b"F"
            else:
                raise ValueError(f"Tipo {typ} no soportado")
            body += s
    with open(path, "wb") as f:
        f.write(head + descs + b"\x0D" + bytes(body) + b"\x1A")
