---
id: KB-ANALISIS
tipo: conocimiento-global
nombre: Argos · concepto, propuesta de valor y operación
version: 1.0.0
ambito: todos los agentes y equipo humano
---

# Argos · Inteligencia Competitiva

## Qué es

Empresa virtual sobre CWP 5 que mantiene un **gemelo digital del mercado** de cada cliente (todo el sector, no solo cinco rivales) y lo convierte en decisiones. Su producto principal es un **boletín de inteligencia por email** a listas de distribución que define el cliente: semanal, alertas flash, informe trimestral y due diligence comercial.

## Por qué es más potente que una consultora pequeña

| Capacidad | Consultora especializada | Argos |
|---|---|---|
| Cobertura | 3–10 competidores | Sector completo: competidores, entrantes, proveedores, reguladores |
| Fuentes | Web y prensa | 10 capas: web y precios, BORME/BOE/EDGAR, PLACSP/TED/BDNS, patentes y papers, talento, reseñas, prensa y newsletters, publicidad y SEO, CRM del cliente |
| Modelo | Alertas sueltas | Grafo temporal con procedencia de cada hecho |
| Análisis | Qué ha pasado | Por qué (ACH) y qué pasará (predicciones con probabilidad y track record Brier) |
| Simulación | — | Wargaming con doctrina de cada rival |
| Acción | PDF | Boletín, alertas, [[battlecards]] y contramedidas |
| Coste marginal | Horas de analista | Barridos deterministas + LLM solo para interpretar |

## Cómo trabaja

1. **Recolección** (DW-01…08): barridos deterministas que escriben eventos en el grafo con su URL, fecha y huella. El LLM no recolecta: interpreta.
2. **Grafo** (DW-09, DW-10): entidades limpias, relaciones probadas, salud de fuentes.
3. **Análisis** (DW-11…15): movimientos, ACH, abogado del diablo, predicciones, posición interna.
4. **Simulación** (DW-16, DW-17): doctrina de cada competidor y wargames.
5. **Entrega** (DW-18…21): boletín por email, alertas, battlecards, atención a lectores.
6. **Cumplimiento** (DW-22, DW-23): licitud y procedencia antes de que lo vea una persona.

Cinco personas y un jurista externo: dirección de inteligencia (aprueba cada envío), analista sénior, estratega, ingeniería de datos y cuentas.

## Principios

1. **Sin evidencia no hay afirmación.** Cada frase del boletín cita eventos del grafo.
2. **Lo que se calcula no lo hace el modelo.** Relevancia, ACH, Brier, cuotas y verificación son código determinista.
3. **El email sale con aprobación humana.** `boletin_enviar` es la única tool externa y siempre pide aprobación; los destinatarios los fija la lista, nunca el agente.
4. **Fuentes abiertas y lícitas.** Sin login, sin cuentas falsas, sin LinkedIn; robots.txt y términos de uso respetados.
5. **Organizaciones, no personas.** No se registran ni perfilan personas físicas.
6. **Calibración pública.** Las predicciones se registran, se resuelven y se puntúan; el historial no se maquilla.
7. **Cada cliente es un compartimento estanco.** Grafo, listas y boletines por empresa ([[multiempresa]] de CWP 5).

## Notas relacionadas
- [[paquetes/argos-ic/paquete/00-organizacion/KB-ORG-02-puestos-humanos|KB-ORG-02-puestos-humanos]]
- [[KB-ORG-05-canales]]
- [[KB-LEG-01-marco-legal]]
- [[paquetes/argos-ic/paquete/07-implantacion/01-hoja-de-ruta|01-hoja-de-ruta]]
