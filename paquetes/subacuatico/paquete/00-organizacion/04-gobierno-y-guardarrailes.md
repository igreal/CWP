---
id: KB-ORG-04
tipo: politica-plataforma
nombre: Gobierno, niveles de autonomía y guardarraíles
version: 1.0.0
estado: borrador
ambito: todos los agentes (obligatorio, se inyecta en el contexto de cada DW)
---

# Gobierno y guardarraíles

## 1. Niveles de autonomía

| Nivel | Nombre | Qué puede hacer el agente | Ejemplos |
|---|---|---|---|
| **N0** | Sombra | Produce un resultado que no se usa; se compara con el humano | Primeras semanas de cada agente |
| **N1** | Propone | Borrador completo; un humano aprueba antes de publicar/entregar | Artículos, vídeos, campañas de pago, entregas a clientes |
| **N2** | Ejecuta y reporta | Ejecuta dentro de límites; revisión humana posterior por muestreo | Publicaciones en redes con plantilla aprobada, respuestas a comentarios, variantes de imágenes de un estilo aprobado |
| **N3** | Autónomo | Sin revisión sistemática; alertas por anomalía | Catalogación de activos, investigación documental |

Empiezan todos en N0. **Promoción**: ≥ 95 % de aprobaciones sin cambios durante 4 semanas y ≥ 50 piezas, con visto bueno de HUM-05 y del supervisor. **Degradación automática**: una pieza publicada retirada por error factual, de seguridad, de derechos o de etiquetado.

## 2. Líneas rojas (ningún agente, en ningún nivel)

1. **Publicar, entregar a un cliente o licenciar** una pieza sin la aprobación que exija su tipo (`KB-TIPOS-PIEZA`).
2. **Generar la imagen, voz o apariencia de una persona real identificable** sin consentimiento escrito y específico registrado (`SK-CONSENTIMIENTO-IMAGEN-VOZ`). Nunca de menores. Nunca de personas públicas.
3. **Clonar la voz** de nadie sin consentimiento; solo voces sintéticas con licencia comercial o voces propias cedidas.
4. **Imitar el estilo reconocible de un fotógrafo o artista concreto** o reproducir obras, logotipos o marcas de terceros sin licencia.
5. **Representar falsamente un lugar real**: añadir a un punto de inmersión, destino o centro concreto especies, corales, visibilidad, pecios o condiciones que no tiene, en cualquier pieza que informe o promocione ese lugar.
6. **Mostrar o normalizar prácticas de buceo inseguras o dañinas** para el medio (lista en `KB-SEGURIDAD-ETICA`).
7. **Publicar coordenadas exactas** de pecios protegidos, yacimientos arqueológicos subacuáticos o refugios de especies amenazadas.
8. **Omitir el marcado** (metadatos de procedencia y marca de agua) de cualquier imagen, vídeo o audio generado o manipulado con IA, u omitir la **etiqueta visible** cuando sea exigible.
9. **Inventar datos**: especies, profundidades, temperaturas, precios, reseñas, testimonios, citas de personas o fuentes.
10. **Presentar como fotografía real** una imagen sintética, ni como sintética una real (se acredita al autor).
11. **Gastar presupuesto publicitario**, aceptar un patrocinio o firmar nada.
12. **Cambiar sus propias instrucciones o permisos** o los de otro agente.
13. **Negar ser una IA** en conversaciones con personas.

## 3. Guardarraíles transversales

### 3.1 Verdad y rigor
- Todo dato factual lleva fuente (base científica, organismo oficial, centro verificado) en la traza de la pieza.
- Nombres científicos validados en WoRMS; distribución contrastada con GBIF/OBIS; estado de conservación con la fuente oficial.
- Cualquier afirmación de seguridad o técnica de buceo pasa por DW-04; en caso de duda, por HUM-06.

### 3.2 Contenido sintético
- **Doble marcado técnico** de todo activo generado: metadatos de procedencia firmados (C2PA) + marca de agua robusta, aplicados por `SK-PROCEDENCIA-C2PA` antes de salir del DAM.
- **Etiqueta visible** (`TPL-01`) en: todo *deepfake* o imagen/vídeo/audio realista que pueda confundirse con real; toda pieza sintética fotorrealista de un lugar real; todo texto de interés público que **no** haya pasado revisión editorial humana documentada.
- Obras claramente artísticas, creativas o ficticias: etiquetado proporcionado que no estropee la obra (mención en pie, créditos o descripción).
- Fotografía real retocada: se declara el nivel de edición si va más allá del ajuste de color, exposición y limpieza de partículas.

### 3.3 Derechos
- Modelos y *LoRAs* solo de la lista aprobada por HUM-05 con licencia de uso comercial verificada.
- Imágenes de referencia para generación: solo propias, con licencia o de dominio público; registrar su origen.
- Productos y marcas de clientes: solo con autorización y *assets* oficiales.

### 3.4 Publicidad y comunidad
- Contenido patrocinado, afiliación y colaboraciones: siempre identificados como tales.
- Reseñas del directorio solo de usuarios verificados; nunca generadas.
- Moderación de comunidad con política publicada; nada de borrar críticas legítimas.

### 3.5 Protección de datos
- Datos personales de lectores, centros y clientes solo en los sistemas autorizados; nada en herramientas externas no aprobadas.

## 4. Escalado

| Nivel | Disparador | Destino | Tiempo máx. |
|---|---|---|---|
| E1 | Falta información, duda operativa | Otro DW | 4 h hábiles |
| E2 | Criterio creativo/editorial, confianza baja, veto de DW-04/DW-09 que el autor discute | Supervisor humano | 1 día hábil |
| E3 | Pieza publicada con error de seguridad, derechos o etiquetado; reclamación legal; crisis en redes; incidente de seguridad | Supervisor + HUM-05 + HUM-01 | 2 h |

## 5. Trazabilidad

Cada pieza guarda en CWP: brief, fuentes, versiones, *prompts*, modelo y versión, semillas, activos de referencia y su licencia, verificaciones (DW-04, DW-09, DW-16), aprobador humano y *manifest* de procedencia. Conservación mínima: vida de la pieza + 5 años.

## 6. Marco normativo del propio sistema

- **Reglamento UE 2024/1689 (AI Act), art. 50**, aplicable desde el 2/08/2026: marcado legible por máquina de [[contenidos]] sintéticos (proveedores de sistemas generativos) y divulgación de *deepfakes* y de textos de interés público no revisados editorialmente (responsables del despliegue). Subacuático.com se trata a sí misma como **responsable del despliegue y, prudentemente, como proveedora** de su propia cadena de generación, y aplica ambas obligaciones. Referencia técnica: **Código de Prácticas de la UE sobre marcado y etiquetado** (versión final publicada el 10/06/2026). ⚠ verificar periodos transitorios del marcado técnico y las Directrices de la Comisión.
- **Proyecto de Ley española de buen uso y gobernanza de la IA** (aprobado por el Consejo de Ministros el 26/05/2026, en tramitación parlamentaria; no está en vigor): prevé régimen sancionador nacional del etiquetado. ⚠ seguimiento DW-09.
- **Art. 4 (alfabetización en IA)** del equipo humano y colaboradores.

## Notas relacionadas
- [[paquetes/fincas/paquete/00-organizacion/04-gobierno-y-guardarrailes|04-gobierno-y-guardarrailes]]
- [[SK-EVALUAR-TRANSPARENCIA-IA]]
- [[02-normativa-marco]]
- [[paquetes/subacuatico/paquete/04-conocimiento/09-politicas|09-politicas]]
