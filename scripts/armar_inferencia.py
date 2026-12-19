"""Arma inferencia.json, los datos de la página /inferencia del Mapa.

Los números y los grafos salen de los resultados publicados en cada repo
(data/causal/*.json en main); acá solo están los textos, en español e inglés.
Se corre a mano cuando cambia un análisis:

  python scripts/armar_inferencia.py
"""
import json
from datetime import date
from pathlib import Path

import httpx

SALIDA = Path(__file__).resolve().parent.parent / "inferencia.json"
CRUDO = "https://raw.githubusercontent.com/Viny2030/{repo}/main/{ruta}"
WEB = "https://github.com/Viny2030/{repo}/blob/main/{ruta}"


def b(es, en):
    return {"es": es, "en": en}


NODOS = {
    "compras": {
        "organismo": b("Organismo", "Agency"), "periodo": b("Período", "Period"), "rubro": b("Rubro", "Category"),
        "modalidad": b("Modalidad", "Contract form"), "monto": b("Monto estimado", "Estimated amount"),
        "historial": b("Historial", "Track record"), "mercado": b("Tamaño del mercado", "Market size"),
        "urgencia": b("Urgencia", "Urgency"), "captura": b("Captura", "Capture"),
        "procedimiento": b("Procedimiento", "Procedure"), "difusion": b("Difusión", "Publicity"),
        "oferentes": b("Oferentes", "Bidders"), "adjudicado": b("Adjudicado", "Awarded"),
        "recurrencia": b("Gana un conocido", "Known firm wins"), "concentracion": b("Concentración", "Concentration")},
    "puerta": {
        "organismo": b("Organismo", "Agency"), "periodo": b("Período", "Period"), "sector": b("Sector", "Sector"),
        "agenda": b("Agenda del organismo", "Agency agenda"), "red_previa": b("Vínculos previos", "Prior ties"),
        "paso": b("Paso público-privado", "Public-private move"), "influencia": b("Influencia", "Influence"),
        "via": b("Tipo de compra", "Purchase route"), "favor": b("Compras al sector", "Sector purchases")},
    "gasto": {
        "ritmo": b("Ritmo de ejecución", "Spending pace"), "programa": b("Tipo de programa", "Programme type"),
        "prioridad": b("Prioridad política", "Political priority"), "plan_cancelado": b("Plan cancelado", "Cancelled plan"),
        "caja": b("Cuotas de pago", "Payment quotas"), "recorte": b("Baja del crédito", "Credit cut"),
        "gasto": b("Gasto", "Spending")},
    "mandato": {
        "calendario": b("Calendario electoral", "Electoral calendar"), "senador": b("Rasgos del senador", "Senator traits"),
        "dia": b("Sesión del día", "Day's session"), "bloque": b("Decisión del bloque", "Bloc decision"),
        "ultimo_anio": b("Último año", "Final year"), "reeleccion": b("Reelección", "Re-election"),
        "campania": b("Campaña", "Campaign"), "salud": b("Salud", "Health"), "ausencia": b("Ausencia", "Absence")},
}
# docs/CAUSAL_AJUSTE.md: el análisis es una cuenta exacta y su JSON no trae grafo
GRAFO_AJUSTE = {
    "nodos": [
        {"id": "base", "nombre": b("Crédito anterior", "Prior credit"), "observado": True},
        {"id": "ley", "nombre": b("Ley o prórroga", "Law or rollover"), "observado": True},
        {"id": "ipc", "nombre": b("Inflación", "Inflation"), "observado": True},
        {"id": "recaudacion", "nombre": b("Recaudación y meta fiscal", "Revenue and fiscal target"), "observado": False},
        {"id": "original", "nombre": b("Crédito original", "Original credit"), "observado": True},
        {"id": "normas", "nombre": b("Decretos y DA", "Decrees"), "observado": True},
        {"id": "vigente", "nombre": b("Crédito vigente", "Current credit"), "observado": True},
        {"id": "real", "nombre": b("Crédito real", "Real credit"), "observado": True}],
    "aristas": [["base", "original"], ["ley", "original"], ["original", "vigente"], ["normas", "vigente"],
                ["vigente", "real"], ["ipc", "real"], ["ipc", "normas"], ["ipc", "recaudacion"],
                ["recaudacion", "normas"], ["recaudacion", "ley"]],
    "tratamiento": ["ipc", "normas"], "resultado": "real"}

NO_ESTIMABLES = [
    {"sitio": b("Justicia", "Justice"),
     "motivo": b("Las causas son de juzgados provinciales y las vacantes, de la justicia federal y nacional: no se pueden cruzar.",
                 "Cases come from provincial courts and vacancies from federal and national ones: they cannot be matched.")},
    {"sitio": b("MEACI", "MEACI"),
     "motivo": b("Son 31 casos y solo se conoce el año de la sanción.",
                 "There are 31 cases and only the year of the sanction is known.")},
    {"sitio": b("Diputados", "Chamber of Deputies"),
     "motivo": b("Falta el detalle de asistencia por votación.", "Attendance by vote is not available.")},
    {"sitio": b("Vectores", "Influence vectors"),
     "motivo": b("Son puntajes de expertos, sin un resultado medible.",
                 "These are expert scores, without a measurable outcome.")},
]

PUNTOS = b("puntos porcentuales", "percentage points")


def grafo(clave, dag, tratamiento, resultado):
    nombres = NODOS[clave]
    return {"nodos": [{"id": n["id"], "nombre": nombres[n["id"]], "observado": n["observado"]} for n in dag["nodos"]],
            "aristas": [[a["origen"], a["destino"]] for a in dag["aristas"]],
            "tratamiento": [tratamiento], "resultado": resultado}


def fila(es, en, valor, ic=None, control=False):
    return {"nombre": b(es, en), "valor": round(valor, 6), "ic": [round(x, 6) for x in ic] if ic else None,
            "control": control}


def leer(repo, ruta):
    r = httpx.get(CRUDO.format(repo=repo, ruta=ruta), timeout=60, follow_redirects=True)
    r.raise_for_status()
    return r.json()


def enlaces(repo, nombre, datos, preregistro=True):
    e = {"informe": WEB.format(repo=repo, ruta=f"docs/{nombre}.md"),
         "datos": WEB.format(repo=repo, ruta=f"data/causal/{datos}.json")}
    if preregistro:
        e["preregistro"] = WEB.format(repo=repo, ruta=f"docs/{nombre}_PREREGISTRO.md")
    return e


def no_concluyente(*resultados):
    """La página no puede decir otra cosa que lo que dice el análisis."""
    otros = {r["veredicto"] for r in resultados} - {"no concluyente", "no se estima"}
    if otros:
        raise ValueError(f"cambió un veredicto, hay que revisar los textos: {otros}")
    return "no_concluyente"


def compras(d):
    h1, h2 = d["H1_recurrente_24m"], d["H2_adjudicatarios"]
    pct = lambda e: (100 * e["efecto"], [100 * x for x in e["ic95"]])  # noqa: E731
    return {
        "id": "compras", "sitio": b("Contratos e Integridad", "Contracts and Integrity"),
        "pregunta": b("¿Usar compulsa abreviada en vez de licitación privada favorece a los proveedores conocidos?",
                      "Does using an abbreviated tender instead of a private tender favour known suppliers?"),
        "veredicto": no_concluyente(h1, h2),
        "respuesta": b("No se encontró ese efecto. Al comparar procesos parecidos, del mismo organismo, año, rubro y monto, "
                       "la diferencia no se distingue de cero.",
                       "No such effect was found. Comparing similar processes (same agency, year, category and amount), "
                       "the difference cannot be told apart from zero."),
        "graficos": [
            {"titulo": b("Cambio en la probabilidad de que gane un proveedor de los últimos 24 meses",
                         "Change in the probability that a supplier from the last 24 months wins"), "unidad": PUNTOS,
             "filas": [fila("Entre procesos parecidos", "Among similar processes", *pct(h1["principal"])),
                       fila("Regresión de contraste", "Cross-check regression", *pct(h1["regresion"]))]},
            {"titulo": b("Cambio en la cantidad de proveedores que ganan", "Change in the number of winning suppliers"),
             "unidad": b("proveedores por proceso", "suppliers per process"),
             "filas": [fila("Entre procesos parecidos", "Among similar processes",
                            h2["principal"]["efecto"], h2["principal"]["ic95"]),
                       fila("Regresión de contraste (no lo confirma)", "Cross-check regression (does not confirm it)",
                            h2["regresion"]["efecto"], h2["regresion"]["ic95"])]}],
        "limites": b("COMPR.AR no publica cuántas ofertas recibe cada proceso. Tampoco se observan el tamaño del mercado, "
                     "la urgencia ni la captura.",
                     "COMPR.AR does not publish how many bids each process receives. Market size, urgency and capture are "
                     "not observed either."),
        "grafo": grafo("compras", d["dag"], "procedimiento", "recurrencia"),
        "enlaces": enlaces("Integridad", "CAUSAL_COMPRAS", "compras")}


def puerta(d):
    f = lambda es, en, k: fila(es, en, d[k]["efecto"]["efecto"], d[k]["efecto"]["ic95"])  # noqa: E731
    return {
        "id": "puerta", "sitio": b("Declaraciones juradas (Decla)", "Asset declarations (Decla)"),
        "pregunta": b("Cuando alguien pasa de un sector privado a un organismo, o al revés, ¿el organismo le compra más a ese sector?",
                      "When someone moves from a private sector to an agency, or the other way round, does the agency buy "
                      "more from that sector?"),
        "veredicto": no_concluyente(*(d[k] for k in ("E_participacion", "E_no_abierto", "S_participacion", "S_no_abierto"))),
        "respuesta": b("No se encontró ese efecto. En las entradas, las compras al sector ya venían subiendo antes del paso: "
                       "comparar solo antes y después engañaría.",
                       "No such effect was found. For entries, purchases from the sector were already rising before the move: "
                       "a plain before-and-after comparison would mislead."),
        "graficos": [{"titulo": b("Cambio después del paso", "Change after the move"), "unidad": PUNTOS, "filas": [
            f("Entrada: participación del sector", "Entry: sector share", "E_participacion"),
            f("Entrada: compras por vías no abiertas", "Entry: purchases through non-open routes", "E_no_abierto"),
            f("Salida: participación del sector", "Exit: sector share", "S_participacion")]}],
        "limites": b("Se mide el sector completo, así que un favor a una sola empresa se diluye y no queda descartado. "
                     "Un paso declarado no es una infracción.",
                     "The whole sector is measured, so a favour to a single firm is diluted and is not ruled out. "
                     "A declared move is not a violation."),
        "grafo": grafo("puerta", d["dag"], "paso", "favor"),
        "enlaces": enlaces("Integridad", "CAUSAL_DECLA", "puerta_giratoria")}


def ajuste(d):
    partes = [("inflacion", "Inflación, con el crédito congelado", "Inflation, with frozen credit"),
              ("punto_de_partida", "Punto de partida (prórroga)", "Starting point (rollover)"),
              ("normas", "Decretos y decisiones administrativas", "Decrees and administrative decisions"),
              ("variacion_real", "Resultado: variación real", "Result: real change")]
    return {
        "id": "ajuste", "sitio": b("Ajuste presupuestario", "Budget adjustment"),
        "pregunta": b("¿La caída real del presupuesto la hicieron los decretos o la inflación?",
                      "Was the real fall of the budget caused by decrees or by inflation?"),
        "veredicto": "cuenta_exacta",
        "respuesta": b("La inflación. Los decretos y decisiones administrativas, en el total, aumentaron el crédito en pesos, "
                       "pero menos de lo que subieron los precios.",
                       "Inflation. Overall, decrees and administrative decisions raised credit in pesos, but by less than "
                       "prices rose."),
        "graficos": [{"titulo": b(f"De {c['desde']} a {c['hasta']}", f"From {c['desde']} to {c['hasta']}"), "tipo": "barras",
                      "unidad": b("% del crédito del año anterior", "% of the previous year's credit"),
                      "filas": [fila(es, en, c["total"]["pct_base"][k]) for k, es, en in partes]}
                     for c in d["comparaciones"] if not c["parcial"]],
        "limites": b("Es crédito, no gasto ejecutado. No dice que haya sido involuntario: decidir cuánto actualizar el "
                     "presupuesto también es una decisión.",
                     "This is credit, not actual spending. It does not mean it was unintended: deciding how much to update "
                     "the budget is also a decision."),
        "grafo": GRAFO_AJUSTE, "enlaces": enlaces("Ajuste", "CAUSAL_AJUSTE", "ajuste", preregistro=False)}


def gasto(d):
    g1, g2 = d["G1_resto_del_anio"], d["G2_tres_meses"]
    f = lambda es, en, e, control=False: fila(es, en, e["perdida"], e["ic95"], control)  # noqa: E731
    return {
        "id": "gasto", "sitio": b("Ajuste presupuestario", "Budget adjustment"),
        "pregunta": b("Cuando a un programa le bajan el crédito, ¿gasta menos?",
                      "When a programme's credit is cut, does it spend less?"),
        "veredicto": no_concluyente(g1, g2),
        "respuesta": b("Gasta menos después, pero más de la mitad de esa diferencia ya existía antes del recorte. "
                       "No se puede atribuir toda al recorte.",
                       "It spends less afterwards, but more than half of that gap already existed before the cut. "
                       "It cannot all be attributed to the cut."),
        "graficos": [{"titulo": b("Gasto que se pierde", "Spending lost"),
                      "unidad": b("puntos de gasto por cada punto de crédito recortado",
                                  "points of spending per point of credit cut"), "filas": [
                          f("Resto del año", "Rest of the year", g1["efecto"]),
                          f("Tres meses siguientes", "Next three months", g2["efecto"]),
                          f("Control: tres meses anteriores (debía dar cero)", "Check: previous three months (should be zero)",
                            g2["control_falso"], control=True)]}],
        "limites": b("Junta todas las normas, sin distinguir cuál hizo cada recorte. No se observan la prioridad política ni "
                     "los planes ya cancelados.",
                     "It pools all legal instruments, without telling which one made each cut. Political priority and already "
                     "cancelled plans are not observed."),
        "grafo": grafo("gasto", d["dag"], "recorte", "gasto"), "enlaces": enlaces("Ajuste", "CAUSAL_GASTO", "gasto")}


def mandato(d):
    return {
        "id": "mandato", "sitio": b("Senado", "Senate"),
        "pregunta": b("¿El último año de mandato aumenta las ausencias de los senadores?",
                      "Does the final year of the term increase senators' absences?"),
        "veredicto": no_concluyente(d),
        "respuesta": b("No se encontró ese aumento. La diferencia va en sentido contrario, pero no se confirma al comparar "
                       "senadores del mismo partido el mismo día.",
                       "No such increase was found. The difference goes the other way, but it is not confirmed when comparing "
                       "senators of the same party on the same day."),
        "graficos": [{"titulo": b("Cambio en las ausencias durante el último año", "Change in absences during the final year"),
                      "unidad": PUNTOS, "filas": [
                          fila("Frente a los demás senadores", "Against all other senators",
                               d["efecto"]["efecto"], d["efecto"]["ic95"]),
                          fila("Mismo partido y mismo día", "Same party and same day",
                               d["mismo_partido_y_dia"]["efecto"], d["mismo_partido_y_dia"]["ic95"])]}],
        "limites": b("Son 34 días de sesión: la fuente no tiene todas las votaciones. \"Ausente\" incluye licencias y misiones "
                     "oficiales. Ningún senador se nombra ni se puntúa.",
                     "It covers 34 session days: the source does not have every vote. \"Absent\" includes leave and official "
                     "missions. No senator is named or scored."),
        "grafo": grafo("mandato", d["dag"], "ultimo_anio", "ausencia"),
        "enlaces": enlaces("monitor_legistativo_senadores", "CAUSAL_MANDATO", "mandato")}


def armar() -> dict:
    return {"actualizado": date.today().isoformat(), "analisis": [
        compras(leer("Integridad", "data/causal/compras.json")),
        puerta(leer("Integridad", "data/causal/puerta_giratoria.json")),
        ajuste(leer("Ajuste", "data/causal/ajuste.json")),
        gasto(leer("Ajuste", "data/causal/gasto.json")),
        mandato(leer("monitor_legistativo_senadores", "data/causal/mandato.json")),
    ], "no_estimables": NO_ESTIMABLES}


if __name__ == "__main__":
    SALIDA.write_text(json.dumps(armar(), ensure_ascii=False, indent=1), encoding="utf-8")
    print("->", SALIDA)
