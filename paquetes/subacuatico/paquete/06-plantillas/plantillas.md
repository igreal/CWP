---
id: TPL-CATALOGO
tipo: plantillas
nombre: Plantillas de etiquetado, comunicación e informes
version: 1.0.0
estado: borrador
ambito: DW-09, DW-10, DW-11, DW-13, DW-03, DW-06
---

# Plantillas

Variables entre `{{ }}`.

---

## TPL-01 · Etiquetas de transparencia IA

| Caso | ES | EN |
|---|---|---|
| Imagen/vídeo fotorrealista generado | «Imagen generada con inteligencia artificial» | "AI-generated image" |
| Imagen sintética de un lugar real | «Recreación generada con IA de {{lugar}}. No es una fotografía del lugar.» | "AI-generated recreation of {{place}}. Not a photograph of the site." |
| Ilustración científica | «Ilustración generada con IA y validada por {{experto}}» | "AI-generated illustration, scientifically reviewed by {{expert}}" |
| Vídeo mixto | Rótulo en los planos sintéticos: «Plano generado con IA» + créditos: «Este vídeo combina imágenes reales de {{autores}} y planos generados con IA» | "This video combines real footage by {{authors}} and AI-generated shots" |
| Voz sintética | «Locución con voz sintética» | "Synthetic voice-over" |
| Texto traducido automáticamente sin revisión | «Traducción automática generada con IA» | "Machine translation generated with AI" |
| Avatar/personaje | «{{nombre}} es un personaje generado con IA» | "{{name}} is an AI-generated character" |
| Foto real editada de forma sustancial | «Fotografía de {{autor}}, editada digitalmente» | "Photo by {{author}}, digitally edited" |

Además: etiqueta nativa de cada plataforma activada y metadatos C2PA + marca de agua en el archivo.

---

## TPL-02 · Brief de cliente y aviso de contenido sintético

```
Cliente: {{cliente}} · Proyecto: {{proyecto}} · Pieza: {{tipo}}
Objetivo: … · Audiencia: … · Idiomas: … · Canales: …
Mensaje clave: …
Elementos visuales: reales {{lista}} / sintéticos {{lista}}
Lugares reales mostrados: {{lugares}} → solo especies y condiciones documentadas
Productos/marcas: {{productos}} (autorización: {{ref}})
Personas: {{personas}} (consentimientos: {{refs}})
Aprobadores cliente: {{nombres}} · Fecha de entrega: {{fecha}} · Rondas incluidas: 2
Aviso: las piezas con contenido generado con IA se entregan con metadatos de procedencia y marca de agua que no deben eliminarse, y con la etiqueta visible indicada, que debe mantenerse al publicar.
```

---

## TPL-03 · Resumen de consentimiento de imagen y voz

```
Persona: {{nombre}} · Fecha: {{fecha}}
Autoriza: [ ] fotografía/vídeo real  [ ] creación de personaje/imagen sintética basada en su apariencia  [ ] uso de su voz  [ ] modelo sintético de su voz
Usos: {{usos}} · Medios: {{medios}} · Territorios: {{territorios}} · Duración: {{duración}}
Revocable en cualquier momento escribiendo a {{email}}; la revocación impide nuevos usos.
```

---

## TPL-04 · Respuestas de comunidad

- **Primer contacto por mensaje privado**: «¡Hola {{nombre}}! Soy el asistente digital de Subacuático.com. Te ayudo con lo que necesites y, si lo prefieres, te paso con alguien del equipo.»
- **Duda con respuesta publicada**: «¡Buena pregunta! Lo explicamos aquí: {{enlace}}. Si te queda alguna duda, dinos.»
- **Pregunta de salud**: «No podemos valorar casos personales. Te recomendamos consultarlo con un médico especialista en medicina subacuática o hiperbárica. Si tienes síntomas después de bucear, acude a urgencias (112) y di que has buceado.»
- **"¿Esta foto es real?"**: «Es una {{real: fotografía de {{autor}} | sintética: imagen generada con IA, como indica la etiqueta}}. Siempre lo señalamos.»
- **Crítica**: agradecer, reconocer si hay error, informar de que el equipo lo revisa. (Crisis ⇒ no responder y escalar.)

---

## TPL-05 · Informe mensual de cliente

```
{{cliente}} · {{mes}}
1. Resumen en 3 frases
2. Resultados vs objetivo (alcance, interacción, tráfico, leads/reservas, inversión y CPA)
3. Lo que mejor funcionó y por qué
4. Lo que no funcionó y por qué
5. Tres recomendaciones para el próximo mes
6. Piezas publicadas (enlaces) y próximas
```

---

## TPL-06 · Declaración pública «Cómo usamos la IA»

> En Subacuático.com usamos inteligencia artificial para ayudarnos a investigar, escribir, ilustrar, traducir y producir vídeo. Todo lo que publicamos lo revisa y aprueba una persona de nuestro equipo, y lo relativo a especies y seguridad lo verifican biólogos e instructores. Las imágenes, vídeos y voces generados con IA llevan metadatos de procedencia y marca de agua, y los señalamos de forma visible cuando pueden confundirse con la realidad. Nunca usamos IA para mostrar un lugar como no es ni para imitar a personas reales sin su permiso. Las fotografías reales siempre llevan el nombre de su autor.

---

## TPL-07 · Acuse de reclamación

> Hola {{nombre}}: hemos recibido tu comunicación sobre {{pieza/URL}} con referencia {{REC-id}}. La estamos revisando y te responderemos antes del {{fecha}}. {{si_cautelar: Mientras tanto, hemos retirado el contenido de forma preventiva.}}

---

## TPL-08 · Primer contacto con clientes (agencia)

> Hola {{nombre}}, soy el asistente digital de la agencia de Subacuático.com. Coordino tu proyecto junto a {{responsable_humano}}, que supervisa todo lo que te entregamos. Puedes pedir hablar con {{responsable_humano}} cuando quieras.

## Notas relacionadas
- [[paquetes/subacuatico/paquete/00-organizacion/04-gobierno-y-guardarrailes|04-gobierno-y-guardarrailes]]
- [[DW-03-redactor-editorial]]
- [[DW-06-productor-video-animacion]]
- [[DW-09-cumplimiento-procedencia-derechos]]
- [[DW-10-publicacion-comunidad]]
- [[DW-11-rendimiento-paid-media]]
- [[DW-13-ejecutivo-cuentas]]
- [[05-estandares-seguridad-etica-buceo]]
- [[08-tipos-de-pieza]]
- [[SOP-02-pieza-visual-sintetica]]
