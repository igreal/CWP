---
id: KB-EST-01
nombre: Guía de estilo y contrato del boletín
area: inteligencia/
---

# Guía de estilo y contrato del boletín

El boletín es el producto. Se lee en 60 segundos y premia a quien profundiza.

## Estructura

1. **En 60 segundos**: 3–5 puntos, cada uno ≤ 280 caracteres, lo más importante primero.
2. **Secciones** (máximo 8, con 1–8 elementos): p. ej. «Movimientos de la competencia», «Mercado y regulación», «Señales tempranas», «Nuestra posición».
3. **Predicciones registradas** esta semana.
4. **Nuestro historial** (track record) cuando haya predicciones resueltas.
5. **Fuentes** numeradas con fecha, fuente y enlace (las genera el sistema desde las evidencias).

## Cada elemento

- **Titular** (8–160): el hecho con sujeto y verbo. «Rival contrata 8 comerciales en Lisboa».
- **Lectura** (20–1.200): qué significa, con probabilidad si es una inferencia.
- **Qué significa para nosotros** (10–600): impacto concreto en el cliente.
- **Acción recomendada** (opcional, ≤ 400): verbo, dueño si se conoce, plazo.
- **Prioridad**: alta (actuar esta semana), media (vigilar), baja (contexto).
- **Evidencias**: ids `EV-…` (al menos una).

## Por lista

| Lista | Enfoque |
|---|---|
| direccion | Estrategia, M&A, entrantes, regulación, predicciones; máx. 6 elementos |
| comercial | Precios, campañas, [[battlecards]], cuentas en riesgo, licitaciones |
| alertas | Un solo elemento, prioridad alta |

## Estilo

Frases cortas. Verbos en activa. Cifras con fuente. Nombres de empresas, nunca de personas. Sin adjetivos de relleno («impresionante», «agresivo») salvo que la evidencia lo sostenga. Sin certezas absolutas. Sin recomendaciones de inversión.

## Contrato (`boletin_preparar`)

```json
{
  "titulo": "Semana 43 · Rival prepara Portugal y sube precios",
  "desde": "2026-10-19", "hasta": "2026-10-25",
  "resumen": [
    "Rival acelera la contratación comercial en Lisboa: probable apertura en Portugal antes de marzo (70 %).",
    "Subida media del 6 % en las tarifas de Competidor Dos: ventana para captar clientes sensibles al precio."
  ],
  "secciones": [{
    "titulo": "Movimientos de la competencia",
    "items": [{
      "titular": "Rival contrata 8 comerciales en Lisboa",
      "lectura": "Ocho ofertas comerciales nuevas en Lisboa en 30 días, URLs nuevas en portugués y una sociedad registrada en Portugal apuntan a una apertura.",
      "probabilidad": 0.7,
      "implicacion": "Nuestras cuentas portuguesas quedan expuestas en las renovaciones de Q1.",
      "accion": "Comercial: adelantar las renovaciones de Q1 en Portugal antes del 30/11.",
      "prioridad": "alta",
      "entidades": ["E-00003"],
      "evidencias": ["EV-00112", "EV-00118", "EV-00131"]
    }]
  }],
  "predicciones": ["P-00021"],
  "incluir_track_record": true,
  "firma": "Dirección de Inteligencia"
}
```

## Verificación determinista (`boletin_verificar`)

Bloquea: evidencia o entidad inexistente, predicción inexistente, emails, teléfonos, DNI/NIE, IBAN, certezas absolutas, recomendaciones de inversión, lista sin destinatarios. Avisa: evidencia sin URL, evidencia anterior al periodo, lenguaje estimativo sin probabilidad.

Después, **DW-23** comprueba que cada evidencia dice lo que el texto afirma y **DW-22** revisa lo legal. Solo entonces se pide la aprobación de HUM-01.

## Notas relacionadas
- [[analisis-semanal-sector]]
- [[verificacion-procedencia]]
- [[KB-LEG-01-marco-legal]]
- [[KB-MET-01-metodo-inteligencia]]
