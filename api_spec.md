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
| GET | `/servicios` | List of the 11 monitored sites (id + URL) |
| GET | `/status` | Live ping of all 11 sites (30s cache) |
| GET | `/api/informe` | Aggregated freshness report + latest cross-validation run (600s cache) |
| GET | `/informe` | HTML view of `/api/informe` |
| GET | `/funcionamiento` / `/funcionamiento.json` | Per-site "fuente → proceso → dato → salida" documentation |
| GET | `/grafo` | Interactive relationship graph between sites |
| GET | `/manual` / `/en/manual` | User manual (ES/EN) |

### IRI — Índice de Riesgo Institucional

| Method | Endpoint | Description |
|---|---|---|
| GET | `/iri/resumen` | Global IRI summary + breakdown by area |
| GET | `/iri/datos` | IRI score for every organism (146 total) |
| GET | `/iri/top-riesgo` | Top N highest-risk organisms (`?n=`) |

**Example — GET /iri/resumen:**
```json
{
  "global": {
    "total_organismos": 146,
    "iri_promedio_global": 40.38,
    "iri_max": 97.86,
    "iri_min": 0.19,
    "alto_riesgo": 5,
    "medio_riesgo": 80,
    "dato_parcial": 29,
    "bajo_riesgo": 49,
    "datos_actualizados": "2026-12-13T01:59:37"
  },
  "por_area": [
    { "Area": "Poder Judicial — Nacional", "organismos": 6, "iri_promedio": 59.72, "iri_max": 97.86 }
  ]
}
```

**Example — GET /iri/top-riesgo:**
```json
{
  "n": 10,
  "organismos": [
    {
      "Organismo": "Cámara Nacional de Apelaciones en las Relaciones de Consumo",
      "Area": "Poder Judicial — Nacional",
      "Riesgo Financiero": 100.0,
      "Riesgo Contratación": "",
      "Riesgo Operativo": 100.0,
      "Riesgo Datos": 90.0,
      "IRI (Score)": 97.86,
      "Estado": "🔴 ALTO"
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
