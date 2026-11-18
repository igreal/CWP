---
id: KB-NORMATIVA-PUBLICIDAD
tipo: conocimiento-global
nombre: Normativa de publicidad, afiliación, IA, derechos y normas de plataformas
version: 2.0.0
estado: vigente
responsable: HUM-03
ambito: DW-03, DW-04, DW-05, DW-06, DW-08, DW-09, DW-10, DW-11
---

# Normativa aplicable

Revisada a 13/10/2026. No es asesoramiento jurídico: lo marcado `⚠ verificar` lo confirma HUM-03 antes de aplicarlo.

## 1. Identificación de la publicidad (España)

| Norma | Qué exige | Cómo lo cumplimos |
|---|---|---|
| **Ley 34/2002 (LSSI), art. 20** | Las comunicaciones comerciales por vía electrónica deben ser **claramente identificables** como tales e indicar en nombre de quién se hacen | Divulgación de afiliación y patrocinio visible al inicio de cada pieza y en cada canal |
| **Ley 34/1988 General de Publicidad** y **Ley 3/1991 de Competencia Desleal, art. 26** | Es desleal y engañosa la **publicidad encubierta**: presentar como información contenido pagado sin decirlo claramente | Contenido patrocinado rotulado «Publicidad» / «Contenido patrocinado por…»; la marca no decide la valoración editorial |
| **Ley 13/2022 General de Comunicación Audiovisual** (arts. 94 y ss.) y **RD 444/2024** (usuarios de especial relevancia) | Los creadores que superan los umbrales (ingresos y audiencia ⚠ verificar cifras vigentes) se inscriben en el registro y cumplen las obligaciones de comunicaciones comerciales y protección de menores | Hoy no aplica; DW-07 vigila los umbrales y avisa a HUM-01 si se acercan |
| **Código de conducta sobre el uso de influencers en la publicidad** (Autocontrol/AEA) | Identificar la publicidad con términos claros («publicidad», «publi», «patrocinado por», «colaboración pagada», «embajador de»), al principio y sin esconder entre hashtags | `#publicidad` o «Publicidad ·» en la primera línea; para afiliación «Contiene enlaces de afiliado» |
| **Ley 34/2002, art. 21** | Prohibidos los correos comerciales no solicitados | La newsletter, si se crea, solo con consentimiento; los agentes no envían correos |

## 2. Afiliación

- La relación de afiliación se declara siempre (aunque no haya pago por adelantado): «Este artículo contiene enlaces de afiliado: si compras a través de ellos, el departamento recibe una comisión sin coste adicional para ti».
- **Amazon Afiliados** (acuerdo operativo, ⚠ verificar versión vigente): incluir la frase «En calidad de Afiliado de Amazon, el departamento obtiene ingresos por las compras adscritas que cumplen los requisitos aplicables»; no mostrar precios ni valoraciones de Amazon salvo vía su API con fecha y hora; no usar enlaces de Amazon en correos, PDF ni dispositivos fuera de línea; no ocultar el destino del enlace (sin redirecciones propias que lo disfracen); no comprar a través de los propios enlaces.
- **Redes (Awin…) y programas de viajes**: cumplir las condiciones de cada programa (prohibición de pujar por la marca en buscadores, de cupones no autorizados, de usar el logotipo sin permiso). HUM-05 resume las condiciones en `programas.yaml → reglas`.
- **Google Search**: los enlaces de afiliado llevan `rel="sponsored"` (y `noopener`); las reseñas deben aportar valor propio y evidencia de evaluación (sistema de reseñas de Google): sin prueba propia, se dice cómo se ha evaluado.

## 3. Contenido generado con IA

| Norma / plataforma | Exigencia | Cómo lo cumplimos |
|---|---|---|
| **Reglamento (UE) 2024/1689 (Ley de IA), art. 50.4** — aplicable desde el 2/8/2026 | Quien despliega IA que genere o manipule imagen, audio o vídeo que constituya una ultrasuplantación (*deep fake*) debe revelar que es artificial. Los **textos** publicados para informar al público también, salvo que hayan pasado revisión humana con responsabilidad editorial | Rótulo «Imágenes generadas con IA» en imágenes/vídeos sintéticos realistas y declaración en la plataforma; los artículos tienen revisión editorial (DW-05 + aprobación de HUM-04) y responsable editorial (HUM-01) |
| **YouTube** | Declarar el contenido alterado o sintético realista (casilla de contenido alterado, `containsSyntheticMedia`) y la promoción pagada (casilla «incluye promoción pagada») | MCP-YOUTUBE lo marca según los metadatos de la pieza |
| **Instagram / Meta** | Etiqueta «Información de IA» para contenido fotorrealista generado; contenido de marca con la herramienta de colaboración pagada | DW-06 pide a HUM-04 activar la etiqueta de colaboración pagada en la app cuando hay patrocinio (la API no lo permite) y el texto lo declara siempre |
| **TikTok** | Etiqueta de contenido generado por IA (`is_aigc`) y conmutador de contenido de marca para colaboraciones | MCP-TIKTOK los activa según la pieza |

## 4. Propiedad intelectual e imagen

- **Texto**: nunca copiar ni parafrasear de cerca; la cita (art. 32 TRLPI) solo para análisis o crítica, breve, entrecomillada y con fuente.
- **Imágenes y vídeo**: solo propias, generadas por el departamento, de bancos con licencia (Pexels: uso gratuito, se acredita igualmente) o cedidas por escrito por el autor/marca. Las fotos de producto de las tiendas solo si el programa de afiliación lo permite.
- **Música**: solo pistas con licencia guardadas en `datos/<departamento>/musica/` (p. ej. Biblioteca de audio de YouTube, comprobando la licencia de cada pista) — nunca música comercial.
- **Marcas registradas**: se pueden nombrar para describir productos; no usar logotipos de forma que sugiera patrocinio; no en miniaturas salvo producto real fotografiado con licencia.
- **Derecho a la propia imagen** (LO 1/1982): no publicar personas identificables sin consentimiento; con IA no se generan personas reales.

## 5. Normas de las plataformas (resumen operativo)

| Plataforma | Puntos que más afectan al departamento |
|---|---|
| YouTube | Spam y metadatos engañosos (títulos, etiquetas y miniaturas acordes al contenido); contenido peligroso (no mostrar prácticas contrarias a `KB-SEGURIDAD-ETICA`); derechos de autor (Content ID) |
| Instagram | Directrices de la comunidad; contenido de marca; los enlaces no son clicables en pies de foto (enlace en la bio) |
| TikTok | Normas de la comunidad (actividades peligrosas), contenido de marca, etiquetado de IA; sin auditoría de la app solo publicación privada |
| WordPress / Google | Políticas de spam de Google: nada de contenido masivo de poco valor, *cloaking* ni texto oculto |

## 6. Protección de datos

Comentarios, correos de marcas y analítica: RGPD y LOPDGDD. Base: interés legítimo para responder y gestionar relaciones comerciales; GA4 con banner de consentimiento en la web (responsabilidad de HUM-06). Los agentes no exportan datos personales fuera de los sistemas autorizados.

## Notas relacionadas
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-03-redactor|DW-03-redactor]]
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-04-disenador-video|DW-04-disenador-video]]
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-05-responsable-calidad|DW-05-responsable-calidad]]
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-06-responsable-publicacion|DW-06-responsable-publicacion]]
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-08-gestor-afiliacion|DW-08-gestor-afiliacion]]
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-09-alianzas-patrocinios|DW-09-alianzas-patrocinios]]
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-10-comunidad|DW-10-comunidad]]
- [[paquetes/2bajocero/kit-base/paquete/01-agentes/DW-11-verificador-seguridad|DW-11-verificador-seguridad]]
- [[paquetes/subacuatico-afiliados/paquete/04-conocimiento/07-normativa-publicidad|07-normativa-publicidad]]
- [[paquetes/subacuatico/paquete/00-organizacion/04-gobierno-y-guardarrailes|04-gobierno-y-guardarrailes]]
- [[02-normativa-marco]]
- [[paquetes/subacuatico/paquete/04-conocimiento/09-politicas|09-politicas]]
