"""Reduce un .xlsx de referencia a plantilla: cabecera + una fila de estilo, sin datos.

Uso (desde la raíz del repo):
  python mcp-servers/scripts/slim_excel_plantilla.py --entrada origen.xlsx --salida dest.xlsx --cabecera 5
"""
from __future__ import annotations

import argparse
from datetime import date, datetime
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter


def slim_workbook(src: Path, dest: Path, cabecera: int) -> None:
    wb = load_workbook(src)
    for name in wb.sheetnames:
        ws = wb[name]
        last = int(ws.max_row or 0)
        last_col = int(ws.max_column or 0)
        if last > cabecera:
            for cell in ws[cabecera + 1]:
                cell.value = None
            if last > cabecera + 1:
                ws.delete_rows(cabecera + 2, last - cabecera - 1)
        for row in ws.iter_rows(min_row=1, max_row=min(cabecera, last), max_col=last_col):
            for cell in row:
                if isinstance(cell.value, (datetime, date)):
                    cell.value = None
        if last_col >= 1:
            end_row = cabecera + 1 if int(ws.max_row or 0) > cabecera else cabecera
            if ws.auto_filter.ref:
                ws.auto_filter.ref = f"A{cabecera}:{get_column_letter(last_col)}{end_row}"
    dest.parent.mkdir(parents=True, exist_ok=True)
    wb.save(dest)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--entrada", required=True)
    parser.add_argument("--salida", required=True)
    parser.add_argument("--cabecera", type=int, default=1)
    args = parser.parse_args()
    slim_workbook(Path(args.entrada), Path(args.salida), args.cabecera)


if __name__ == "__main__":
    main()
