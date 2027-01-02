# Whitepaper: Índice de Riesgo Institucional (IRI)
## *Institutional Risk Index — Technical Specification*

**Author:** Ph.D. Vicente Humberto Monteverde
**Version:** 1.0 · May 2025
**Platform:** Mapa de Transparencia del Estado Argentino
**Contact:** vhmonte@retina.ar

---

## Abstract / Resumen ejecutivo

The Institutional Risk Index (IRI) is a composite algorithmic indicator designed to flag unusual patterns across government institutions. It is a score with fixed weights, not a probability: a value of 60 does not mean a 60% chance of irregular behavior. It aggregates four weighted risk dimensions — Financial, Procurement, Operational, and Data — into a single interpretable score between 0 and 100. Every component is a transparent rule computed from official data rather than the output of a trained model; the Procurement Risk component, for instance, is the share of direct awards among each agency's procurement procedures. Components without data are left out and the remaining weights are rescaled, so scores are not yet comparable across branches of government. This document describes the methodology, data sources, weighting rationale, validation approach, and known limitations of the IRI.

---

## 1. Motivation

Traditional anti-corruption tools rely on post-hoc audits, whistleblowers, or journalistic investigation. These mechanisms are slow, expensive, and reactive. The IRI offers a proactive, data-driven complement: a continuously updated risk signal derived entirely from official public data.

The theoretical foundation is the *Regressive Income Transfer* (RIT) theory (Monteverde, 2021, 2022), which models systemic corruption as a mechanism of income redistribution from the public to private actors through institutional capture of procurement and budget processes. The IRI operationalizes the RIT theory into a measurable, monitorable index.

---

## 2. Formula
IRI = (R_F × 0.35) + (R_C × 0.30) + (R_O × 0.20) + (R_D × 0.15)

Where each component is normalized to a 0–100 scale:

| Component | Symbol | Weight | Description |
|---|---|---|---|
| Financial Risk | R_F | 35% | Unexecuted credit (Deputies) |
| Procurement Risk | R_C | 30% | Share of direct awards in COMPR.AR |
| Operational Risk | R_O | 20% | Absence rate (Congress); vacancy rate (judiciary) |
| Data Risk | R_D | 15% | Not computed today |

**IRI interpretation:**
- Below 30: low
- 30 to 59.9: medium
- 60 or more: high, only for units with at least two components

These labels rank units for review. They do not establish irregularities.

---

## 3. Component definitions

Each component is a rule-based indicator on a 0–100 scale. No component is estimated with a trained model. The inputs currently available differ by branch.

**Financial Risk (R_F).** For the Chamber of Deputies, the share of the current budget credit left unexecuted in the last closed fiscal year. It is not available for judicial bodies, the Senate or Executive agencies.

**Procurement Risk (R_C).** The percentage of procedures awarded through direct contracting (*contratación directa*) over all procedures awarded by the agency in COMPR.AR during the two most recent fiscal years in the official dataset. Direct contracting covers several legal grounds, some of them competitive to a degree, such as the abbreviated tender. The indicator therefore measures how often the agency departs from open tendering, not irregularity. It is computed only for agencies with at least 20 procedures. Agencies that procure outside COMPR.AR are listed without a score.

**Operational Risk (R_O).** For the Chamber of Deputies, the average absence rate; for its blocs, 60% absence and 40% share of bills not approved, when both are available. For the Senate and its blocs, 1.1 times the absence rate, capped at 100. For judicial bodies, the vacancy rate *v* (share of posts vacant, in percent) as is.

**Data Risk (R_D).** Not computed for any body today. Judicial bodies used a placeholder derived from the vacancy rate until December 2026; it did not measure publication quality and was removed.

The Supreme Court, the Judiciary Council, the Public Prosecutor's Office and the Public Defender's Office are not listed: no body-specific figure is available. In the judiciary, R_O is the only component, so the judicial IRI is the vacancy rate itself.

---

## 4. Aggregation and normalization

Components are expressed on a 0–100 scale and combined with fixed weights. The weights are normative choices by the author, not estimated from data. When a component has no data, it is omitted and the remaining weights are rescaled to add up to 100%; missing values are never imputed. The result is a score, not a percentile or a probability.

Scores are labelled low below 30, medium from 30 to 59.9 and high from 60; units with a single component are never labelled high. Scores should be compared only within the same branch and with the same components available.

As of 29 December 2026, the platform covers 140 units: 11 with two components, 116 with one and 13 with none. No unit has three or four. Figures before 21 December 2026 showed more components per unit because judicial components derived from the vacancy rate, which did not measure finances or data quality, were still counted. For the 77 Executive agencies with a score, the IRI equals their share of direct awards.

---

## 5. Data sources

| Source | Used for |
|---|---|
| COMPR.AR awards (datos.gob.ar) | R_C |
| Official Gazette (BORA), through the Contratos monitor | List of agencies that buy outside COMPR.AR |
| Chamber of Deputies and Presupuesto Abierto, through the Diputados monitor | R_F, R_O |
| Senate, through the Senadores monitor | R_O |
| Judges and vacancies, through the Justicia monitor | R_O |

---

### Procurement signals outside the index

Public works data from CONTRAT.AR are used for two signals shown on `/contratar`: single-bidder awards and frequent bidders that never win in an agency. They are **not** part of the IRI: they cover public works only and few agencies reach the minimum number of cases. Deleted and draft bids are excluded. Winner rotation cannot be assessed with the current data. None of these signals establishes collusion.

`/compras` shows three separate indicators from COMPR.AR, outside the IRI and without a combined score or ranking: the share of direct awards, the share of an agency's competitive tenders won by its top supplier, and the share of awards above 120% of the estimated amount. The direct-award figure there covers three fiscal years and requires 30 procedures, so it differs from R_C.

---

## 6. Validation approach

The IRI has not been validated yet. Three methods are planned:

**6.1 Historical backtesting:** IRI scores will be computed retrospectively for periods with known corruption cases (e.g., Cuadernos de las coimas, Obra Pública cases) and compared to contemporaneous scores. Elevated IRI scores during pre-investigation periods would validate the index's predictive power.

**6.2 Expert review:** The methodology will be reviewed by domain experts in public procurement, judicial administration, and anti-corruption policy.

**6.3 Cross-country comparison:** Where equivalent data exists (Uruguay, Chile), the IRI methodology will be applied to produce comparable scores, enabling cross-country benchmarking.

*Note: Formal validation results will be published in a forthcoming academic paper.*

---

## 7. Limitations

This section is included in the interest of scientific transparency:

- **Correlation, not causation:** A high IRI score indicates high values on the available indicators, not confirmed wrongdoing. Legal determination requires human investigation.
- **Data quality dependency:** The IRI is only as good as the underlying official data. Intentional data manipulation by government entities would degrade score accuracy.
- **Normative weights:** Weights, multipliers and thresholds are the author's choices and have not been calibrated against confirmed cases.
- **Coverage gaps:** Most units have a single component and none has all four. In the judiciary, the only component is the vacancy rate. Scores are not comparable across branches.
- **Temporal lag:** The score is recomputed daily, but the COMPR.AR dataset is published with a delay of several months.

---

## 8. Ethical framework

The IRI is designed to promote transparency, not to accuse. Every output is accompanied by a disclaimer stating that results are algorithmic indicators only. The use of explicit rules ensures that scores are explainable and contestable — any affected institution can review which factors drove their score.

The platform does not store personal data. All processing is based on institutional-level aggregates from official public sources.

---

## 9. Citation

If using the IRI methodology in academic work, please cite:

> Monteverde, V.H. (2025). *Institutional Risk Index (IRI): A composite algorithmic indicator for real-time government transparency monitoring*. Mapa de Transparencia del Estado Argentino. https://mapa.ecosistematransparencia.com.ar

References for the theoretical foundation:

- Monteverde, V.H. (2021). Great corruption – theory of corrupt phenomena. *Journal of Financial Crime*, 28(2), 580–592. https://doi.org/10.1108/JFC-07-2019-0104
- Monteverde, V.H. (2022). The cost of corruption and undue private benefit: Two hidden faces of the same mirror. *Journal of Financial Crime*, 29(2), 653–664. https://doi.org/10.1108/JFC-03-2021-0064

---

## 10. Contact

**Ph.D. Vicente Humberto Monteverde**
vhmonte@retina.ar · viny01958@gmail.com
GitHub: github.com/Viny2030/Mapa_Transparencia

The academic paper is in `paper_academico.md` and the public API in `api_spec.md`.
