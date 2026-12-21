# Algorithmic Transparency Monitoring of the Argentine State:
## The Institutional Risk Index (IRI) and Explainable Risk Rules in Public Procurement

**Author:** Vicente Humberto Monteverde, Ph.D.
**Affiliation:** Independent researcher, Buenos Aires, Argentina
**Contact:** vhmonte@retina.ar
**Keywords:** government transparency, institutional risk, interpretable indicators, public procurement, anti-corruption, open data, GovTech
**Suggested venue:** Journal of Financial Crime · SSRN · arXiv (cs.CY) · Government Information Quarterly

---

## Abstract

This paper presents the Institutional Risk Index (IRI), a composite algorithmic indicator for real-time monitoring of institutional risk across all three branches of the Argentine government. The IRI aggregates four weighted dimensions — Financial Risk (35%), Procurement Risk (30%), Operational Risk (20%), and Data Risk (15%) — into a single interpretable score recomputed daily from the latest official data available. Every component is a transparent rule computed from official data rather than the output of a trained model; the Procurement Risk component, for instance, is the share of direct awards among each agency's procurement procedures. Components without data are left out and the remaining weights are rescaled, so scores are not yet comparable across branches of government. We describe the theoretical foundation (Regressive Income Transfer theory), the technical architecture of the monitoring platform, the data pipeline, the normalization methodology, and the ethical framework governing the system. The platform is open source, deployed in production, and publicly accessible. We discuss implications for government accountability, the replicability of the methodology across other countries, and directions for future research including formal validation against known corruption cases.

---

## 1. Introduction

The measurement of corruption is notoriously difficult. Direct observation is rare by design; proxy indicators tend to be perception-based, infrequent, and coarse-grained. Composite indices such as the Corruption Perceptions Index (Transparency International) and the Control of Corruption indicator (World Bank Governance Indicators) are updated annually and cannot capture rapid institutional deterioration.

Meanwhile, governments increasingly publish real-time operational data — budget execution, procurement records, legislative attendance, judicial performance — as part of open government commitments. This data is rich, machine-readable, and largely underutilized for transparency purposes.

This paper argues that the combination of open government data and transparent, rule-based indicators enables a new class of transparency tools: real-time institutional risk monitors that are proactive rather than reactive, algorithmic rather than perceptual, and interpretable rather than opaque.

We present the Mapa de Transparencia platform and its core innovation, the Institutional Risk Index (IRI), as an operational proof of concept developed for Argentina and designed for international replication.

---

## 2. Theoretical foundation

### 2.1 Regressive Income Transfer theory

The IRI is grounded in the *Regressive Income Transfer* (RIT) theory (Monteverde, 2021, 2022), which models systemic corruption as a structured mechanism of income redistribution. Under RIT, public procurement and budget processes are captured by networks of actors who redirect public resources toward private benefit — not through isolated acts, but through institutionalized patterns detectable in administrative data.

RIT predicts that institutional corruption leaves systematic signatures: abnormal contract award patterns, budget execution clustering, payroll anomalies, and information opacity. The IRI operationalizes these predicted signatures into measurable indicators.

### 2.2 Interpretability in anti-corruption tools

Using procurement data to measure corruption risk is not new (see Ferwerda et al., 2017; Fazekas & Kocsis, 2020). Scores produced by machine learning models, however, are often black boxes, which makes them legally and politically contestable. Explainable AI (XAI) addresses this limitation by attributing each prediction to specific input features (Lundberg & Lee, 2017).

Attribution methods explain a trained model after the fact. This platform takes a simpler route: it uses indicators that are interpretable by design. The contract monitors apply a matrix of explicit rules with published weights. In the Official Gazette monitor the indicators are direct contracting (3.0), a repeated supplier on the same day (2.5), an amount up to 10% below a legal procedure threshold (2.5) and a supplier paid by several agencies (1.5); the last one cannot currently be triggered, because Treasury data do not identify payees. Each alert lists the rules that triggered it, so it can be checked by hand. The weights are expert judgements and have not been calibrated against confirmed cases. These contract-level alerts are separate from the IRI and do not enter its calculation.

Training a supervised classifier would require a set of contracts with confirmed outcomes, which the platform does not have. It remains future work.

Recent work shows that the text of eligibility requirements helps anticipate single bidding before bids are submitted (Longobucco et al., 2026). Single bidding signals low competition rather than corruption, but it is an observable outcome against which rule-based alerts can be tested. The number of bids is not in COMPR.AR's open dataset, yet each procedure's page shows it. In a pre-registered random sample of 200 procedures opened between September 2024 and June 2026, excluding direct awards justified by exclusivity and similar grounds, 22% received a single bid (14% in open tenders, 23% in abbreviated direct contracting and 26% in restricted tenders). None of the three contract-level alerts tested (direct contracting, a supplier that had already won from the same buyer, and an estimated amount just below a procedure threshold) was associated with single bidding; the sample could only detect large differences. The platform draws on that line of work but does not apply its method.

---

## 3. Platform architecture

The Mapa de Transparencia platform consists of twelve sites: a central hub and eleven independent monitors deployed as microservices.

- Three procurement and Executive monitors (Chief of Staff, and two contract monitors with rule-based alerts)
- Two Legislative monitors (Deputies and Senate)
- One Judicial monitor
- One asset declarations monitor
- One budget adjustment monitor
- One monitor of Argentine companies in international corruption cases
- One research module on foreign state influence, which does not yet feed the IRI
- One cross-branch IRI dashboard

The technical stack is intentionally minimal: Python 3, FastAPI, HTTPX for data fetching, deployed on Railway. Data come from official Argentine sources (JGM, COMPR.AR, BORA, CSJN). Most are retrieved automatically every day; a few, such as the payroll of officials, require a manual download. The platform is fully open source (MIT license) and publicly accessible at mapa.ecosistematransparencia.com.ar.

---

## 4. The IRI methodology

### 4.1 Formula

IRI = (R_F × 0.35) + (R_C × 0.30) + (R_O × 0.20) + (R_D × 0.15)

### 4.2 Component specifications

Each component is a rule-based indicator on a 0–100 scale. No component is estimated with a trained model. The inputs currently available differ by branch.

**Financial Risk (R_F).** For the Chamber of Deputies, the share of the current budget credit left unexecuted in the last closed fiscal year. For judicial bodies, a proxy derived from the vacancy rate *v*: 1.5*v*, bounded between 10 and 100. It is not available for the Senate or for Executive agencies.

**Procurement Risk (R_C).** The percentage of procedures awarded through direct contracting (*contratación directa*) over all procedures awarded by the agency in COMPR.AR during the two most recent fiscal years in the official dataset. Direct contracting covers several legal grounds, some of them competitive to a degree, such as the abbreviated tender. The indicator therefore measures how often the agency departs from open tendering, not irregularity. It is computed only for agencies with at least 20 procedures. Agencies that procure outside COMPR.AR are listed without a score.

**Operational Risk (R_O).** For the Chamber of Deputies, the average absence rate; for its blocs, 60% absence and 40% share of bills not approved, when both are available. For the Senate and its blocs, 1.1 times the absence rate, capped at 100. For judicial bodies, 1.2*v*, bounded between 10 and 100.

**Data Risk (R_D).** Currently computed only for judicial bodies, as 0.8*v* + 10, bounded between 15 and 100. It is a placeholder proxy and does not measure publication quality.

For the Supreme Court, the Judiciary Council, the Public Prosecutor's Office and the Public Defender's Office, *v* is the national vacancy rate, since no body-specific figure is available; their multipliers and bounds differ slightly (see the source code).

### 4.3 Normalization and aggregation

Components are expressed on a 0–100 scale and combined with fixed weights. The weights are normative choices by the author, not estimated from data. When a component has no data, it is omitted and the remaining weights are rescaled to add up to 100%; missing values are never imputed. The result is a score, not a percentile or a probability.

Scores are labelled low below 30, medium from 30 to 59.9 and high from 60; units with a single component are never labelled high. Scores should be compared only within the same branch and with the same components available.

---

## 5. Current measurements

As of 20 December 2026, the platform covers 143 units: 34 with three components, 11 with two, 86 with one and 12 with none. No unit has all four. For the 77 Executive agencies with a score, the IRI equals their share of direct awards.

| Group | Units | With a score | Components | Mean IRI | Range |
|---|---|---|---|---|---|
| Executive agencies | 89 | 77 | R_C | 46.5 | 1.1–92.2 |
| Judiciary | 34 | 34 | R_F, R_O, R_D (all from the vacancy rate) | 47.2 | 11.1–97.9 |
| Chamber of Deputies and blocs | 11 | 11 | R_F, R_O | 9.3 | 0.2–14.4 |
| Senate and blocs | 9 | 9 | R_O | 5.5 | 0.0–9.5 |

The groups are measured with different components, so their means should not be ranked against each other.

---

## 6. Validation

The IRI has not been validated yet. Formal validation is planned through three methods:

**Historical backtesting** will compute retrospective IRI scores for periods preceding known corruption investigations (e.g., Cuadernos de las coimas, Obra Pública cases). Elevated scores preceding formal investigations would provide empirical support for the index's predictive validity.

**Expert review** will involve assessment by practitioners in public procurement, anti-corruption policy, and judicial administration to evaluate face validity and identify blind spots.

**Cross-country replication** will apply the IRI methodology to Uruguay and Chile — countries with similar institutional structures but different corruption profiles — to evaluate discriminant validity and international generalizability.

A first test against an observed outcome is reported in Section 2.2: in a sample of 200 procedures, none of the contract-level alerts was associated with single bidding. A second, pre-registered reading of 4,512 procedures from the 77 agencies that carry R_C (up to 100 per agency) found no relationship between the agency's single-bidder rate and R_C (Spearman −0.04, 95% CI −0.25 to 0.18; one agency in common among the top ten of each measure). The pre-registered rule for adopting single bidding as a component was not met: the shrinkage weighs 63% on the common average for the typical agency (the rule required under 50%), because 59 of the 77 agencies have fewer than 100 eligible procedures. Single bidding is therefore reported as descriptive data, not as a component.

*Validation results will be reported in a separate paper.*

---

## 7. Limitations

Coverage is uneven: most units have a single component, so the IRI is not yet the four-dimensional index its formula describes. In the judiciary, three components depend on the same vacancy rate. Direct contracting is a legal procedure and its share also reflects agency size and type of purchase. Weights and thresholds are normative and have not been validated against confirmed cases. COMPR.AR does not include agencies that buy outside the system, and its data are published with a delay of several months.

---

## 8. Ethical framework

The IRI is designed as an accountability tool, not an accusation mechanism. The platform accompanies every score with a disclaimer stating that results are algorithmic risk indicators and do not constitute legal judgment or determination of individual responsibility.

Using rules that are interpretable by design is itself an ethical choice: it ensures that every risk score is contestable, that affected institutions can review the factors driving their score, and that the methodology is transparent to independent reviewers.

No personal data is stored. All analysis operates at the institutional aggregate level using officially published data.

---

## 9. Implications and future directions

**For anti-corruption policy:** The IRI demonstrates that proactive, data-driven risk monitoring is feasible using existing open government data infrastructure. Governments and oversight bodies can integrate IRI-style indicators into regular audit processes.

**For civic technology:** The platform's open-source architecture makes it immediately replicable. Any country with comparable open data infrastructure can fork the repository and adapt the IRI to its institutional context.

**For academic research:** The IRI provides a new source of high-frequency institutional risk data for quantitative research on corruption, governance, and public administration.

**Future directions include:**
- Formal validation study against historical corruption cases
- Extension to provincial and municipal governments
- Development of an international replication toolkit
- Integration with natural language processing for unstructured government documents

---

## 10. Conclusion

The Institutional Risk Index represents a methodological contribution to the measurement of governance quality: a composite risk indicator derived entirely from official public data and made interpretable by explicit, published rules. The Mapa de Transparencia platform demonstrates that this approach is technically feasible, politically neutral, and publicly deployable at low cost.

The most significant implication is replicability: the methodology is country-agnostic, the stack is open source, and the data requirements are met by any country with basic open government infrastructure. Argentina is the pilot; the methodology belongs to the world.

---

## References

- Fazekas, M., & Kocsis, G. (2020). Uncovering high-level corruption: Cross-national objective corruption risk indicators using public procurement data. *British Journal of Political Science*, 50(1), 155–164.
- Ferwerda, J., Deleanu, I., & Unger, B. (2017). Corruption in public procurement: Finding the right indicators. *European Journal on Criminal Policy and Research*, 23(2), 245–267.
- Longobucco, A., Ravenda, F., Alshut, F., Fazekas, M., Garcia-Bernardo, J., Montagnani, D., Raballo, A., Mira, A., & Ferwerda, J. (2026). Open for all, fit for one: LLM-embeddings of procurement eligibility requirements as ex-ante corruption risk signal. arXiv:2612.19432 (preprint, under review). https://doi.org/10.48550/arXiv.2612.19432
- Lundberg, S. M., & Lee, S. I. (2017). A unified approach to interpreting model predictions. *Advances in Neural Information Processing Systems*, 30.
- Monteverde, V.H. (2021). Great corruption – theory of corrupt phenomena. *Journal of Financial Crime*, 28(2), 580–592. https://doi.org/10.1108/JFC-07-2019-0104
- Monteverde, V.H. (2022). The cost of corruption and undue private benefit: Two hidden faces of the same mirror. *Journal of Financial Crime*, 29(2), 653–664. https://doi.org/10.1108/JFC-03-2021-0064
- Transparency International (2024). *Corruption Perceptions Index*. Berlin: TI.
- World Bank (2024). *Worldwide Governance Indicators*. Washington: World Bank Group.

---

*Word count: ~2,000 words (target 3,000–5,000 for final version with validation data)*
*Status: Draft v1.1 (20 December 2026) — methodology rewritten to match the source code; validation pending*
