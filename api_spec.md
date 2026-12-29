# Mapa de Transparencia — Public API Specification
## v1.1.0

**Base URL:** `https://mapa.ecosistematransparencia.com.ar`
**Docs:** `/docs` (Swagger UI) · `/openapi.json` (machine-readable spec)
**Auth:** None required (public read-only API)

---

## Endpoints

### Hub

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Landing page (ES) |
| GET | `/en` | Landing page (EN) |
| GET | `/health` | Health check |
| GET | `/servicios` | List of the 12 monitored sites (id + URL) |
| GET | `/status` | Live ping of all 12 sites (30s cache) |
| GET | `/api/informe` | Aggregated freshness report + latest cross-validation run (600s cache) |
| GET | `/informe` | HTML view of `/api/informe` |
| GET | `/funcionamiento` / `/funcionamiento.json` | Per-site "fuente → proceso → dato → salida" documentation |
| GET | `/grafo` | Interactive relationship graph between sites |
| GET | `/manual` / `/en/manual` | User manual (ES/EN) |

### IRI — Índice de Riesgo Institucional

| Method | Endpoint | Description |
|---|---|---|
| GET | `/iri/resumen` | Global IRI summary + breakdown by area |
| GET | `/iri/datos` | IRI score for every organism (140 on 29 December 2026) |
| GET | `/iri/top-riesgo` | Top N highest-risk organisms (`?n=`) |

**Example — GET /iri/resumen:**
```json
{
  "global": {
    "total_organismos": 140,
    "iri_promedio_global": 37.81,
    "iri_max": 100.0,
    "iri_min": 0.0,
    "alto_riesgo": 0,
    "medio_riesgo": 75,
    "dato_parcial": 29,
    "bajo_riesgo": 52,
    "sin_datos": 13,
    "datos_actualizados": "2026-12-29T17:58:00"
  },
  "por_area": [
    {
      "Area": "Poder Judicial — Nacional",
      "organismos": 6,
      "iri_promedio": 49.58,
      "iri_max": 100.0
    }
  ],
  "fuentes_de_datos": {
    "justicia/magistrados.json": 30,
    "monitor_legistativo/api/bloques": 10,
    "senadores/reporte_partido_senado CSV": 8
  }
}
```

**Example — GET /iri/top-riesgo:**
```json
{
  "n": 1,
  "organismos": [
    {
      "Organismo": "Cámara Nacional de Apelaciones en las Relaciones de Consumo",
      "Area": "Poder Judicial — Nacional",
      "Riesgo Financiero": "",
      "Riesgo Contratación": "",
      "Riesgo Operativo": 100.0,
      "Riesgo Datos": "",
      "IRI (Score)": 100.0,
      "Fuente": "justicia/magistrados.json",
      "Estado": "🟡 MEDIO (dato parcial)",
      "Componentes con dato": 1
    }
  ]
}
```

### Status / Servicios

**Example — GET /servicios:**
```json
{
  "servicios": [
    { "id": "contratos", "url": "https://comprar.ecosistematransparencia.com.ar" },
    { "id": "contratos_v2", "url": "https://contratos.ecosistematransparencia.com.ar" }
  ]
}
```

---

## Data sources

All data is retrieved daily from official Argentine government sources: JGM, COMPR.AR, BORA, TGN, Presupuesto Abierto (MECON), Oficina Anticorrupción, CSJN/Magistratura, Diputados (HCDN), Senado.

## Disclaimer

Este API provee indicadores de riesgo algorítmicos derivados de datos públicos oficiales. No constituye juicio legal, acusación ni determinación de responsabilidad. Uso académico, periodístico y cívico.

**License:** MIT · **Contact:** vhmonte@retina.ar
