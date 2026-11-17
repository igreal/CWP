---
id: KB-TIPOS-PIEZA
tipo: conocimiento-global
nombre: Tipos de pieza
version: 2.0.0
estado: vigente
ambito: todos los agentes
---

# Tipos de pieza

Cada fila del backlog tiene un tipo. El tipo fija la estructura del artículo, la cadena de agentes, quién aprueba y qué divulgación lleva.

| Código | Línea | Cadena | Aprobación | Autonomía máx. | Regla de divulgación |
|---|---|---|---|---|---|
| `comparativa` | Afiliación equipo | DW-01 · DW-02 · DW-08 · DW-03 · DW-04 · DW-05 · DW-06 | HUM-04 (publicación) | N2 | Afiliación arriba del todo + frase de Amazon si aplica |
| `mejores` | Afiliación equipo | DW-01 · DW-02 · DW-08 · DW-03 · DW-04 · DW-05 · DW-06 | HUM-04 | N2 | Afiliación arriba del todo |
| `guia_compra` | Afiliación equipo | DW-01 · DW-02 · DW-08 · DW-03 · DW-04 · DW-05 · DW-06 | HUM-04 | N2 | Afiliación arriba del todo |
| `analisis_producto` | Afiliación equipo | DW-01 · DW-02 · DW-08 · DW-03 · DW-11 · DW-04 · DW-05 · DW-06 | HUM-04 + HUM-02 | N1 | Afiliación + cómo se ha evaluado (sin prueba propia si no la hubo) |
| `guia_destino` | Afiliación viajes | DW-01 · DW-02 · DW-08 · DW-03 · DW-11 · DW-04 · DW-05 · DW-06 | HUM-04 | N2 | Afiliación + imágenes reales del lugar o sintéticas rotuladas como ilustrativas |
| `crucero` | Afiliación viajes | DW-01 · DW-02 · DW-08 · DW-03 · DW-11 · DW-04 · DW-05 · DW-06 | HUM-04 | N2 | Afiliación; nunca precios ni disponibilidad fijos |
| `que_llevar` | Afiliación mixta | DW-01 · DW-02 · DW-08 · DW-03 · DW-04 · DW-05 · DW-06 | HUM-04 | N2 | Afiliación arriba del todo |
| `especie` | Autoridad | DW-01 · DW-02 · DW-03 · DW-11 · DW-04 · DW-05 · DW-06 | HUM-04 | N2 | IA si hay imágenes sintéticas; sin afiliación salvo destino |
| `tecnica` | Autoridad | DW-01 · DW-02 · DW-03 · DW-11 · DW-04 · DW-05 · DW-06 | HUM-04 + HUM-07 si es seguridad | N1 | IA si procede |
| `seguridad` | Autoridad | DW-01 · DW-02 · DW-03 · DW-11 · DW-04 · DW-05 · DW-06 | HUM-03 + HUM-07 | N1 | IA si procede; sin afiliación |
| `actualidad` | Autoridad | DW-01 · DW-02 · DW-03 · DW-11 · DW-04 · DW-05 · DW-06 | HUM-04 | N2 | Fuente citada; sin afiliación |
| `patrocinado` | Marca | DW-09 · DW-02 · DW-08 · DW-03 · DW-04 · DW-05 · DW-06 | HUM-05 + HUM-03 + HUM-04 | N1 | «Publicidad» / «Contenido patrocinado por <marca>» al inicio y en cada canal |

## Estructura por tipo

### `comparativa` / `mejores` («Los 7 mejores ordenadores de buceo para principiantes en 2026»)
1. Entradilla: para quién es y respuesta rápida (los 3 ganadores por perfil) — en las primeras 100 palabras.
2. Aviso de afiliación.
3. Tabla comparativa (modelo, para quién, características clave, pros/contras; **sin precios** de Amazon).
4. Ficha de cada producto: para quién sí y para quién no, lo mejor, lo peor, especificaciones con fuente, botón/enlace.
5. Cómo elegir (criterios que importan de verdad; enlace a la guía de compra).
6. Preguntas frecuentes (3-6, con respuestas cortas).
7. Metodología: cómo hemos seleccionado (especificaciones oficiales, opiniones de instructores, reseñas verificables) y fecha de actualización.

### `guia_compra` («Cómo elegir máscara de buceo»)
Problema → criterios (con explicación técnica sencilla) → errores típicos → recomendaciones por perfil con enlaces → FAQ.

### `analisis_producto`
Solo con fuentes verificables (manual, ficha técnica, opiniones de profesionales). Si **no** hay prueba propia, se dice explícitamente: «Análisis basado en especificaciones y opiniones contrastadas; no lo hemos probado en inmersión». Nunca se simula una prueba.

### `guia_destino` / `crucero` («Bucear en el Mar Rojo en crucero: rutas, temporada y qué ver»)
Resumen (nivel requerido, mejor época, temperatura del agua, visibilidad típica) → puntos de inmersión destacados con nivel → vida marina por temporada (verificada por DW-11) → cómo llegar y dónde dormir (enlaces de alojamiento) → cruceros y centros (enlaces) → seguro de viaje y buceo → seguridad y normas locales (parques marinos, tasas) → FAQ.

### `especie` / `tecnica` / `seguridad` / `actualidad`
Información útil y verificada; enlazado interno a piezas comerciales relacionadas (p. ej. de «tiburón ballena» a la guía de destinos donde verlo). Las de seguridad y técnica siguen `KB-SEGURIDAD-ETICA` y pueden requerir validación de HUM-07.

## Entregables por canal (todas las piezas salvo indicación)

| Canal | Entregable | Duración / tamaño |
|---|---|---|
| Blog | Artículo largo en WordPress + `articulo.html` | ≥ 1.500 palabras (comparativas ≥ 2.000) |
| Blog | Portada (destacada 1200×675) e imagen central (1600×900) | JPG < 400 KB |
| YouTube | Vídeo con resumen sobreimpreso + locución | ~3 min (160-200 s), 1920×1080 |
| YouTube | Miniatura | 1280×720, < 2 MB |
| Shorts / Reels / TikTok | Short vertical con las ideas básicas | 30 s (25-35 s), 1080×1920 |
| Shorts | Miniatura/portada del short | 1080×1920 |
| Instagram | Reel (el short) + opcional carrusel de 5-8 diapositivas para comparativas | — |

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/00-organizacion/05-orquestacion|05-orquestacion]]
- [[paquetes/2bajocero/kit-base/paquete/04-conocimiento/03-tipos-de-pieza|03-tipos-de-pieza]]
- [[paquetes/subacuatico-afiliados/paquete/04-conocimiento/02-backlog|02-backlog]]
- [[paquetes/subacuatico-afiliados/paquete/04-conocimiento/09-afiliacion-playbook|09-afiliacion-playbook]]
