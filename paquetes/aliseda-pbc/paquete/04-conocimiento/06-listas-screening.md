---
id: KB-LISTAS
tipo: conocimiento-global
nombre: Listas de cribado y screening
version: 1.0.0
estado: vigente
ambito: todos los agentes
---

# Listas de cribado y screening

## Listas que se consultan

- **Sanciones financieras UE y ONU** (congelación de fondos): identidades y entidades sancionadas.
- **Terrorismo**: listados UE/ONU de terrorismo y financiación del terrorismo.
- **PRP** (personas con responsabilidad pública): referencia Factiva Dow Jones + listas internas.
- **Jurisdicciones**: listados GAFI (alto riesgo / no cooperantes), OCDE y fuentes nacionales/internacionales de referencia.
- **Listas internas** configuradas por el área.

## Dónde viven

- Ficheros CSV/XLSX en `/data/pbc/listas` con una columna `nombre` (y, si hay, fecha de nacimiento, nacionalidad, tipología, fuente, fecha de lista).
- `pbc_cribar_listas` las recorre con similitud fonética; la fecha de cada lista queda en el expediente.
- Si la carpeta está vacía, el cribado no puede considerarse realizado: se avisa a HUM-08.

## Fases de cribado (manual §9.1)

1. Adquisición de cartera nueva (inmuebles o préstamos).
2. Alta de intervinientes, agentes, colaboradores o proveedores.
3. Ejecución de operación (venta, arrendamiento, préstamos).
4. Periódicamente sobre toda la base.
5. Resolución/terminación u ocupación de activo inmobiliario.
6. Aviso interno de posible sanción/terrorismo/PRP.
7. Examen especial.

## Descarte de falsos positivos

- Contraste por nombre completo, fecha de nacimiento, nacionalidad, tipología de lista y rol.
- Descarte solo con evidencia documental; duda → positivo provisional hasta decisión humana.

## Notas relacionadas
- [[DW-03-screening-alertas]]
- [[SK-GESTION-ALERTAS]]
- [[SK-SCREENING-LISTAS]]
- [[02-manual-pbc]]
