---
id: TPL-CATALOGO
tipo: plantillas
nombre: Plantillas de textos (artículo, YouTube, Instagram, TikTok, divulgaciones y correos)
version: 2.0.0
estado: vigente
ambito: DW-03, DW-05, DW-06, DW-09, DW-10
---

# Plantillas

Variables entre `{{ }}`. Los textos de divulgación exactos por canal los da `af_divulgacion`; estas plantillas indican dónde van.

---

## TPL-DIVULGACION-BLOG · Aviso al principio del artículo

```html
<p class="aviso-afiliacion"><strong>Transparencia:</strong> {{TEXTO_DIVULGACION}}</p>
```
Patrocinio: `<p class="aviso-afiliacion"><strong>Publicidad.</strong> Contenido patrocinado por {{MARCA}}. {{MARCA}} no ha decidido nuestra valoración.</p>`

## TPL-CAJA-PRODUCTO · Ficha de producto en comparativas

```html
<div class="caja-producto">
  <h3>{{N}}. {{PRODUCTO}} — {{PARA_QUIEN_EN_4_PALABRAS}}</h3>
  <p><strong>Para quién sí:</strong> {{PARA_QUIEN_SI}} · <strong>Para quién no:</strong> {{PARA_QUIEN_NO}}</p>
  <ul><li><strong>Lo mejor:</strong> {{PRO_1}}; {{PRO_2}}</li><li><strong>Lo peor:</strong> {{CONTRA_1}}</li>
  <li><strong>Datos clave:</strong> {{ESPEC_1}}, {{ESPEC_2}} (fuente: <a href="{{URL_FICHA}}" target="_blank" rel="noopener">ficha oficial</a>)</li></ul>
  <p><a href="{{ENLACE}}" rel="sponsored noopener" target="_blank">Ver {{PRODUCTO}} en {{TIENDA}}</a></p>
</div>
```

## TPL-METODOLOGIA · Cómo hemos elegido

> Hemos seleccionado estos modelos comparando sus especificaciones oficiales, las recomendaciones de instructores consultados y opiniones verificables de buceadores. {{SI_NO_HAY_PRUEBA: No los hemos probado en inmersión para este artículo.}} Actualizado el {{FECHA}}.

---

## TPL-YOUTUBE-DESCRIPCION

```
{{GANCHO_1_LINEA}}
{{DIVULGACION_YOUTUBE}}

▶ Guía completa: {{URL_ARTICULO}}
🔗 {{PRODUCTO_1}}: {{ENLACE_1}}
🔗 {{PRODUCTO_2}}: {{ENLACE_2}}

Capítulos
00:00 {{CAPITULO_1}}
{{MM:SS}} {{CAPITULO_2}}
…

Equipo y enlaces mencionados: {{URL_ARTICULO}}
{{ROTULO_IA_SI_PROCEDE}}
Créditos: {{CREDITOS}}
Música: {{PISTA}} ({{LICENCIA}})

#buceo #submarinismo {{HASHTAGS_TEMA}}
```

## TPL-YOUTUBE-COMENTARIO · Comentario del canal (se fija a mano)

```
📌 Guía completa y enlaces: {{URL_ARTICULO}}
{{DIVULGACION_YOUTUBE}}
¿{{PREGUNTA_PARA_LA_COMUNIDAD}}?
```

## TPL-INSTAGRAM-PIE · Reel / carrusel

```
{{GANCHO}} · {{DIVULGACION_INSTAGRAM}}

{{2_A_4_LINEAS_DE_VALOR}}

👉 Guía completa en el enlace de la bio.
{{ROTULO_IA_SI_PROCEDE}}

#buceo #submarinismo #scubadiving {{3_A_5_HASHTAGS_TEMA}}
```

## TPL-TIKTOK-TEXTO

```
{{GANCHO_CORTO}} {{DIVULGACION_TIKTOK}} #buceo #scubadiving {{2_A_3_HASHTAGS}}
```

## TPL-SHORT-TITULO

`{{GANCHO_≤_60_CARACTERES}} #Shorts`

---

## TPL-CORREO-MARCA-RECEPCION · Borrador de respuesta a una propuesta (DW-09)

Asunto: `Re: {{ASUNTO}}`

> Hola, {{NOMBRE}}:
>
> Gracias por escribir a Subacuático. Hemos recibido vuestra propuesta sobre {{RESUMEN}} y la estamos valorando.
>
> Para estudiarla bien, ¿nos podéis indicar {{PREGUNTAS: fechas, entregables, canales, presupuesto, condiciones de uso}}?
>
> En Subacuático todo el contenido patrocinado se identifica como publicidad y la valoración editorial es siempre independiente.
>
> Un saludo,
> Equipo de Subacuático

## TPL-CORREO-ASESOR · Consulta al asesor técnico-científico (DW-11)

Asunto: `[Subacuático] Consulta técnica · {{PIEZA}} · {{TEMA}}`

> Hola, {{NOMBRE}}:
>
> Antes de publicar «{{TITULO}}» necesitamos tu criterio sobre:
> 1. {{AFIRMACION_1}} — dudamos porque {{MOTIVO}}.
> 2. …
>
> Fecha prevista de publicación: {{FECHA}}. ¡Gracias!
> Equipo de Subacuático

## TPL-RESPUESTA-COMUNIDAD-SEGURIDAD

> ¡Buena pregunta, {{NOMBRE}}! En general, {{INFORMACION_GENERAL_CON_FUENTE}}. Como cada caso es distinto, lo mejor es que lo consultes con {{un médico especialista en medicina subacuática / tu instructor}} antes de bucear. 🤿

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/04-conocimiento/03-tipos-de-pieza|03-tipos-de-pieza]]
- [[paquetes/2bajocero/kit-base/paquete/06-plantillas/plantillas|plantillas]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-03-redactor|DW-03-redactor]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-05-responsable-calidad|DW-05-responsable-calidad]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-06-responsable-publicacion|DW-06-responsable-publicacion]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-09-alianzas-patrocinios|DW-09-alianzas-patrocinios]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-10-comunidad|DW-10-comunidad]]
- [[paquetes/subacuatico-afiliados/paquete/04-conocimiento/04-guia-estilo|04-guia-estilo]]
- [[03-guia-estilo-editorial]]
