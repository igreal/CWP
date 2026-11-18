---
id: SOP-01
tipo: procedimiento
nombre: Proceso de publicación de Subacuático (de la idea a la analítica)
version: 2.0.0
estado: vigente
propietario: DW-00
aprobador: HUM-04
seguimiento:
  fuente: {mcp: mcp-sheets, tool: sheets_consultar, args: {hoja: backlog, pestana: Backlog, max_filas: 500}, registros: registros}
  id: ID
  titulo: Título propuesto
  estado: Estado
  responsable: Responsable actual
  actualizado: Última actualización
  fecha: Fecha publicación
  zona: Europe/Madrid
  estados:
    Borrador: [p01]
    Pendiente: [p02]
    Planificado: [p03, p04, p05]
    Pendiente de Revisión: [p06, p07]
    Devuelto: [p04, p05]
    Revisado: [p09, p08]
    Publicado: [p10]
  terminales: {Publicado: hecho, Descartado: descartado}
  retrabajo: [Devuelto]
  bloqueo_horas: 48
  ref_regex: 'SUB-\d{4}-\d{4}'
---

# [[SOP-01]] · Proceso de publicación de Subacuático (de la idea a la analítica)

Circuito completo de una pieza, tal como lo define «01 Proceso de Publicación de Subacuatico». Cada fase la ejecuta un agente y la supervisa una persona; los traspasos van por el bus de mensajería y el estado vive en BacklogSubacuatico.

| # | Paso | Quién | Skill | Salida | Plazo |
|---|---|---|---|---|---|
| 1 | Mantener ≥ 10 días de ideas analizando otras webs, búsquedas y el feedback de Analítica; marcar Pendiente o Borrador | DW-01 | SK-INVESTIGAR-TEMAS, SK-PUNTUAR-IDEA, SK-MANTENER-BACKLOG | Filas Pendiente / Borrador | Diario 07:30 |
| 2 | Recoger Pendiente y compromisos de marca; fijar fecha, hora y canal; marcar Planificado | DW-02 | SK-PLANIFICAR-EMISIONES, SK-INTEGRAR-COMPROMISOS | Backlog Planificado + Calendario | Diario 09:00 |
| 3 | Ficha de afiliación de la pieza (productos, enlaces, divulgación) | DW-08 | SK-FICHA-AFILIACION, SK-ENLACES-AFILIADO | ficha-afiliacion.md | ≤ 12 h |
| 4 | Artículo largo en WordPress (borrador) + HTML en la carpeta; guion y textos de redes | DW-03 | SK-REDACTAR-ARTICULO-LARGO, SK-SEO-ONPAGE, SK-GUION-VIDEO, SK-TEXTOS-REDES | Entrada + articulo.html + guion.md | ≤ 24 h |
| 5 | Portada, imagen central, miniaturas de YouTube y Shorts, vídeo de 3 min y short de 30 s; marcar Pendiente de Revisión | DW-04 | SK-IMAGENES-PIEZA, SK-MINIATURAS, SK-VIDEO-YOUTUBE, SK-SHORT-VERTICAL | Ficheros visuales + estado | ≤ 24 h |
| 6 | Revisar cumplimiento normativo y de plataformas, copyright, ortografía y sentido de marca; devolver o marcar Revisado | DW-05 | SK-REVISION-CALIDAD, SK-REVISION-CUMPLIMIENTO, SK-DEVOLVER-PIEZA | revision.md + estado | ≤ 24 h |
| 7 | Verificar especies, datos y seguridad cuando el tipo lo exige | DW-11 | SK-VERIFICAR-HECHOS, SK-VERIFICAR-SEGURIDAD-BUCEO | verificacion.md | ≤ 4 h |
| 8 | Aprobación de la publicación de la pieza | HUM-04 | — | Aprobación en Mi inbox | Antes de la fecha |
| 9 | Programar cada pieza en cada plataforma; marcar Publicado | DW-06 | SK-PROGRAMAR-BLOG, SK-PROGRAMAR-YOUTUBE, SK-PROGRAMAR-INSTAGRAM, SK-PROGRAMAR-TIKTOK | IDs y URLs en el backlog | Tras la aprobación |
| 10 | Revisar métricas, guardar el histórico y pasar conclusiones al Director Creativo | DW-07 | SK-METRICAS-DIARIAS, SK-CONCLUSIONES | Métricas + Conclusiones | Diario 07:00 |

Ninguna fase se salta. Una pieza Devuelto vuelve a Pendiente de Revisión cuando se corrige. Máximo 2 devoluciones por pieza: la tercera decisión es de HUM-03 ([[SOP-07]]). La duración de los vídeos se corrige en la locución (DW-03), no remontando; los enlaces rotos los resuelve DW-08.
Con el modo de publicación en privado, el paso de programar deja todo preparado pero nada visible.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/05-procedimientos/SOP-01-proceso-publicacion|SOP-01-proceso-publicacion]]
- [[paquetes/subacuatico-afiliados/paquete/00-organizacion/05-orquestacion|05-orquestacion]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-00-coordinador-redaccion|DW-00-coordinador-redaccion]]
- [[paquetes/subacuatico-afiliados/paquete/04-conocimiento/02-backlog|02-backlog]]
- [[paquetes/subacuatico-afiliados/paquete/05-procedimientos/SOP-08-publicacion|SOP-08-publicacion]]
