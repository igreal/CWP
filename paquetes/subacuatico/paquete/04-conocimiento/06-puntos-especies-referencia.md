---
id: KB-PUNTOS-ESPECIES
tipo: conocimiento-global
nombre: Puntos de inmersión y especies de referencia
version: 1.0.0
estado: borrador — semilla para completar por DW-02 y validar por HUM-06
ambito: todos los agentes
---

# Puntos de inmersión y especies de referencia

Base semilla. **La fuente de verdad es la ontología en CWP** (entidades `PIN`, `ESP`, `DST`, `CEN`); este documento explica el esquema y siembra las primeras entradas. Los campos marcados `⚠ completar` los rellena DW-02 con fuentes y los valida DW-04/HUM-06 antes de usarse en piezas.

## Esquema de ficha de punto de inmersión

`id · nombre · destino · sensibilidad_geo · tipo (pared, bajo, pecio, cueva, pradera, arrecife, veril) · prof_min · prof_max · nivel_recomendado · acceso (costa/barco) · corrientes · temporada · temp_agua_por_mes · visibilidad_tipica · figura_proteccion · permiso_requerido · especies[] · centros[] · fuentes[] · revisado_el`

## Destinos y zonas semilla (España)

| ID | Zona | Figura de protección | Rasgos generales | Estado de datos |
|---|---|---|---|---|
| DST-0001 | Illes Medes (Girona) | Parque Natural del Montgrí, les Illes Medes i el Baix Ter | Mediterráneo; fondos rocosos, coralígeno, gran abundancia de peces por protección; acceso regulado | ⚠ completar |
| DST-0002 | Cabo de Palos – Islas Hormigas (Murcia) | Reserva marina | Mediterráneo; bajos con gran vida pelágica y meros; pecios conocidos en la zona | ⚠ completar |
| DST-0003 | Cabo de Gata – Níjar (Almería) | Parque natural y reserva marina | Mediterráneo; fondos volcánicos, posidonia | ⚠ completar |
| DST-0004 | Isla de Tabarca (Alicante) | Reserva marina | Mediterráneo; praderas de posidonia, fondos rocosos | ⚠ completar |
| DST-0005 | Islas Columbretes (Castellón) | Reserva marina (acceso muy limitado) | Mediterráneo; islas volcánicas alejadas de costa | ⚠ completar |
| DST-0006 | La Restinga – Mar de las Calmas (El Hierro) | Reserva marina | Atlántico subtropical; fondos volcánicos, aguas claras | ⚠ completar |
| DST-0007 | La Graciosa e islotes del norte de Lanzarote | Reserva marina | Atlántico subtropical | ⚠ completar |
| DST-0008 | Islas Cíes (Pontevedra) | Parque Nacional Marítimo-Terrestre de las Islas Atlánticas de Galicia | Atlántico norte; aguas frías, bosques de algas; buceo con autorización | ⚠ completar |

Los **puntos concretos** de cada zona (nombres, profundidades, niveles) se dan de alta en la ontología por DW-02 con fuentes de centros y organismos, nunca de memoria.

## Especies semilla

| ID | Nombre científico | Nombre común (es) | Zona | Notas de conservación y observación |
|---|---|---|---|---|
| ESP-0001 | *Epinephelus marginatus* | Mero | Mediterráneo y Atlántico oriental | Especie emblemática y vulnerable; muy confiado en reservas. No alimentar |
| ESP-0002 | *Posidonia oceanica* | Posidonia | Endémica del Mediterráneo | Hábitat prioritario; no fondear sobre ella; no es un alga |
| ESP-0003 | *Pinna nobilis* | Nacra | Endémica del Mediterráneo | En peligro crítico tras mortalidad masiva desde 2016; cualquier ejemplar vivo es relevante: no tocar, no difundir ubicación |
| ESP-0004 | *Squatina squatina* | Angelote | Atlántico oriental; Canarias como refugio importante | En peligro crítico; no molestar, distancia |
| ESP-0005 | *Hippocampus guttulatus* | Caballito de mar narizón | Mediterráneo y Atlántico | Frágil; sin flash reiterado ni manipulación |
| ESP-0006 | *Corallium rubrum* | Coral rojo | Mediterráneo, zonas en penumbra y cuevas | Crecimiento muy lento; no tocar |
| ESP-0007 | *Paramuricea clavata* | Gorgonia roja | Mediterráneo, paredes | Sensible a golpes de aleta y a olas de calor marinas |
| ESP-0008 | *Muraena helena* | Morena | Mediterráneo y Atlántico | Habitual en grietas; no alimentar |
| ESP-0009 | *Octopus vulgaris* | Pulpo común | Mediterráneo y Atlántico | No sacarlo de su guarida |
| ESP-0010 | *Sparisoma cretense* | Vieja | Canarias y Mediterráneo | Dimorfismo sexual de color: cuidado en ilustraciones |
| ESP-0011 | *Sciaena umbra* | Corvallo | Mediterráneo y Atlántico | Frecuente en reservas; tímido |

⚠ Todos los estados de conservación se confirman con la fuente oficial vigente (UICN, Catálogo Español de Especies Amenazadas) antes de citarlos en una pieza.

## Reglas de uso

- Una pieza sobre un lugar concreto solo cita especies vinculadas a ese `PIN`/`DST` con fuente.
- Las especies con sensibilidad `restringido` no se asocian públicamente a puntos concretos.

## Notas relacionadas
- [[DW-02-investigador-documentalista]]
- [[00-ontologia]]
- [[paquetes/subacuatico/paquete/04-conocimiento/01-glosario|01-glosario]]
- [[04-guia-visual-sintetica]]
- [[05-estandares-seguridad-etica-buceo]]
