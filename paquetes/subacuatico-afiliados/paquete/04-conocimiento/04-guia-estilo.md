---
id: KB-GUIA-ESTILO
tipo: conocimiento-global
nombre: Guía de estilo editorial y SEO on-page
version: 2.0.0
estado: vigente
responsable: HUM-02
ambito: DW-01, DW-03, DW-04, DW-05, DW-06, DW-09, DW-10
---

# Guía de estilo

## Voz

- **Español de España**, cercano y apasionado, riguroso: un instructor con experiencia que te habla como a un compañero de inmersión. Tuteo.
- Frases cortas, voz activa, verbos concretos. Párrafos de 2-4 líneas. Nada de relleno («en el apasionante mundo del buceo…»).
- Seguridad y respeto al medio integrados con naturalidad, sin sermones.
- Humor ligero ocasional; nunca a costa de la seguridad ni de otras personas.
- Se firma como «Redacción de Subacuático». Nunca se finge una experiencia personal.

## Convenciones

| Tema | Regla |
|---|---|
| Unidades | Métricas (m, °C, bar, kg); profundidades «a 18 m»; temperatura del agua «26-28 °C» |
| Especies | Nombre común + nombre científico en cursiva la primera vez: tiburón ballena (*Rhincodon typus*) |
| Certificaciones | Genéricas («Open Water», «Advanced», «nitrox») salvo que el tema sea una certificadora |
| Marcas y modelos | Como las escribe el fabricante (Suunto Zoop Novo, Mares Puck Pro+) |
| Fechas | «en octubre», «de noviembre a abril»; año cuando importe |
| Precios | Nunca precios de Amazon; rangos orientativos «gama de entrada (< 300 €)» solo si la fuente es la ficha oficial y con fecha |
| Siglas | Desarrolladas la primera vez: EDC (enfermedad descompresiva), DSMB (boya de descompresión) |
| Extranjerismos | Solo los de uso real en buceo (liveaboard → «crucero de buceo (liveaboard)» la primera vez) |

## Artículo largo (estructura base)

1. **Título SEO** (≤ 60 caracteres, palabra clave al principio, año en comparativas).
2. **Entradilla** (2-3 frases) con la respuesta y para quién es.
3. **Aviso de afiliación/patrocinio** si aplica (`TPL-DIVULGACION-BLOG`).
4. **Índice** (artículos > 1.500 palabras).
5. Cuerpo con **H2** por intención (qué, cómo elegir, comparativa, cada producto/punto, consejos de seguridad, FAQ) y H3 dentro. Sin H1 en el cuerpo.
6. **Tabla** cuando se comparan ≥ 3 cosas.
7. **FAQ** (3-6 preguntas reales, del autocompletado o de Reddit).
8. **Cierre** con la recomendación final y enlaces internos.
9. **Fuentes y créditos** (fichas oficiales, estudios, créditos de imágenes) y «Actualizado el …».

## SEO on-page (checklist de DW-03)

- Palabra clave principal en título, URL (slug corto), primer párrafo, un H2 y el `alt` de la imagen destacada; variantes semánticas a lo largo del texto, sin repetir forzado.
- Meta descripción (extracto) ≤ 155 caracteres con beneficio claro.
- 3-6 enlaces internos con anclas descriptivas (consultar `wp_buscar_entradas`); 2-5 enlaces externos a fuentes de autoridad (fabricantes, DAN, parques marinos) con `target="_blank"`.
- Enlaces de afiliado: `rel="sponsored noopener"` y `target="_blank"`.
- Imágenes con `alt` descriptivo (qué se ve, no relleno de palabras clave) y créditos.
- Longitud: la que la intención necesita; mínimo 1.500 palabras en piezas largas, 2.000 en comparativas.

## HTML permitido

`h2, h3, p, ul, ol, li, strong, em, a, table, thead, tbody, tr, th, td, figure, img, figcaption, blockquote`, bloque de aviso `<p class="aviso-afiliacion">…</p>` y caja de producto `<div class="caja-producto">…</div>`. Sin estilos en línea ni scripts.

## Textos para vídeo y redes

- **Guion de YouTube (3 min)**: gancho (0-10 s: la promesa), contexto (10-30 s), 4-6 bloques con una idea cada uno (el resumen del artículo), recomendación final, llamada a la acción («guía completa y enlaces en la descripción»). 310-370 palabras de locución (la voz lee ~1,9 palabras/s → 160-195 s; el vídeo dura lo que dura la locución). Cada bloque con un texto sobreimpreso de ≤ 12 palabras.
- **Short (30 s)**: gancho en 1,5 s, 3 ideas básicas, cierre con «guía completa en el enlace de la bio». 50-62 palabras (26-33 s). Textos en pantalla ≤ 8 palabras.
- **Pies de foto**: primera línea = gancho + divulgación; cuerpo de 2-4 líneas; llamada a la acción; hashtags (`KB-CANALES`).

## Notas relacionadas
- [[paquetes/2bajocero/conocimiento_departamentos/buceo/conocimiento/04-guia-estilo|04-guia-estilo]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-01-director-creativo|DW-01-director-creativo]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-03-redactor|DW-03-redactor]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-04-disenador-video|DW-04-disenador-video]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-05-responsable-calidad|DW-05-responsable-calidad]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-06-responsable-publicacion|DW-06-responsable-publicacion]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-09-alianzas-patrocinios|DW-09-alianzas-patrocinios]]
- [[paquetes/subacuatico-afiliados/paquete/01-agentes/DW-10-comunidad|DW-10-comunidad]]
- [[paquetes/subacuatico-afiliados/paquete/02-skills/SK-SEO-ONPAGE|SK-SEO-ONPAGE]]
- [[paquetes/subacuatico-afiliados/paquete/04-conocimiento/03-tipos-de-pieza|03-tipos-de-pieza]]
- [[03-guia-estilo-editorial]]
