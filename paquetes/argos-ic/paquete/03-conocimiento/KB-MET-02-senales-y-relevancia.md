---
id: KB-MET-02
nombre: Taxonomía de señales y relevancia
area: inteligencia/
---

# Taxonomía de señales y relevancia

**Relevancia = peso de capa × peso de tipo × peso del nivel de la entidad** (0–1), calculada por el grafo. Los pesos se ajustan por cliente en `vigilancia.yaml → relevancia`.

| Capa | Peso | Tipos habituales |
|---|---|---|
| corporativo | 1,0 | fusion_adquisicion, ampliacion_capital, cambio_directivo, concurso_acreedores |
| interno | 1,0 | posición en CRM |
| publico | 0,9 | adjudicacion, licitacion, subvencion |
| regulacion | 0,9 | norma |
| web | 0,8 | cambio_precio, producto_nuevo, producto_retirado, cambio_mensaje, url_nueva |
| innovacion | 0,8 | patente, release, publicación |
| talento | 0,7 | contratacion_masiva |
| mercado | 0,7 | ranking, cuota de voz |
| publicidad | 0,6 | campana_ads |
| medios | 0,6 | noticia |
| voz | 0,5 | resena_patron |

| Nivel de entidad | Peso |
|---|---|
| competidor_directo, propia | 1,0 |
| entrante | 0,9 |
| cliente, regulador | 0,8 |
| competidor_indirecto | 0,7 |
| proveedor, mercado | 0,6 |

## Umbrales

- **≥ 0,5**: se publica en el canal de su capa.
- **≥ `alerta_flash` (0,75 por defecto)** o acto corporativo mayor: también en `senales.criticas`.
- `contratacion_masiva`: ≥ 5 ofertas nuevas de una función en 30 días.
- `resena_patron`: subida ≥ 10 puntos del % de reseñas negativas.

## Señales compuestas (lecturas típicas)

| Combinación | Lectura habitual |
|---|---|
| contratación comercial en un país + URLs nuevas en ese idioma + registro mercantil local | entrada en un mercado |
| ampliación de capital + contratación de ingeniería + patentes | nuevo producto o plataforma |
| subida de precios + campaña de ads de valor + cambio de mensaje | giro a margen o a segmento alto |
| quejas de atención al alza + ofertas de soporte + caída de rating | crisis operativa explotable |
| adjudicaciones públicas repetidas en un CPV | especialización sectorial |

## Notas relacionadas
- [[KB-ORG-05-canales]]
- [[triaje-senales]]
- [[KB-FUE-01-catalogo-fuentes]]
- [[KB-OPS-01-configuracion-cliente]]
