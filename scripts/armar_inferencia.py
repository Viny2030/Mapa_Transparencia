r"""Arma inferencia.json, los datos de la página /inferencia del Mapa.

Los números y los grafos salen de los resultados publicados en cada repo
(data/causal/*.json en main); acá solo están los textos, en español e inglés.
Se corre a mano cuando cambia un análisis:

  python scripts/armar_inferencia.py
  python scripts/armar_inferencia.py --local ..\   # lee los repos de una carpeta, sin publicar
"""
import argparse
import json
from datetime import date
from itertools import combinations
from math import erf, sqrt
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

# Flechas que las pruebas publicadas piden y que el grafo de origen todavía no trae. Se agregan
# al dibujo; las predicciones que cuentan los textos siguen siendo las del grafo original.
FLECHAS_AGREGADAS = {
    # "Gana un conocido" solo existe si hubo adjudicación: se estudia sobre los adjudicados
    "compras": [("adjudicado", "recurrencia")],
    # las tres pruebas contradichas de puerta_giratoria_grafo.json
    "puerta": [("organismo", "via"), ("periodo", "via"), ("sector", "via")],
    # P2 y P3 de mandato_grafo.json
    "mandato": [("calendario", "bloque"), ("ultimo_anio", "bloque")],
}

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
SIN_COMPARAR = ("Sin comparar parecidos", "Without matching similar cases")


# ── Papel de cada recuadro ──────────────────────────────────────────────────
def _alcanza(aristas, desde, al_reves=False):
    """Todo lo que está después de `desde` (o antes, si al_reves)."""
    visto, pendientes = set(), [desde]
    while pendientes:
        n = pendientes.pop()
        for a, d in aristas:
            origen, destino = (d, a) if al_reves else (a, d)
            if origen == n and destino not in visto:
                visto.add(destino)
                pendientes.append(destino)
    return visto


def separados(aristas, x, y, z):
    """x e y independientes dado z según el grafo (grafo ancestral moralizado)."""
    vivos = {x, y, *z}.union(*(_alcanza(aristas, n, True) for n in {x, y, *z}))
    vecinos = {n: set() for n in vivos}
    for hijo in vivos:
        padres = [a for a, d in aristas if d == hijo]
        for a, d in [(p, hijo) for p in padres] + list(combinations(padres, 2)):
            vecinos[a].add(d)
            vecinos[d].add(a)
    visto, pendientes = set(z), [x]
    while pendientes:
        n = pendientes.pop()
        if n == y:
            return False
        if n not in visto:
            visto.add(n)
            pendientes.extend(vecinos[n] - visto)
    return True


def papel(n, observado, aristas, causa, resultado, controles):
    """Qué lugar ocupa un recuadro en la pregunta. Sale del grafo, no se escribe a mano."""
    if n in (causa, resultado):
        return "causa" if n == causa else "resultado"
    if n in _alcanza(aristas, causa):
        return "paso" if resultado in _alcanza(aristas, n) else "posterior"
    sin_causa = [a for a in aristas if a[0] != causa]
    influye_causa = causa in _alcanza(aristas, n)
    influye_resultado = resultado in _alcanza(sin_causa, n)
    if influye_causa and influye_resultado:
        if observado:
            if n in controles:
                return "controlado"
            if not separados(sin_causa, n, causa, controles):
                raise ValueError(f"{n}: confusor observado sin controlar")
            return "bloqueado"
        return "no_observado"
    return "solo_resultado" if influye_resultado else "solo_causa"


def grafo(clave, dag, tratamiento, resultado, controles):
    nombres, aristas = NODOS[clave], [[a["origen"], a["destino"]] for a in dag["aristas"]]
    aristas += [list(f) for f in FLECHAS_AGREGADAS.get(clave, []) if list(f) not in aristas]
    # el papel de lo observado se mira sin lo no observado, que se informa aparte
    ocultos = {n["id"] for n in dag["nodos"] if not n["observado"]} - _alcanza(aristas, tratamiento)
    visibles = [a for a in aristas if not ocultos & set(a)]
    return {"nodos": [{"id": n["id"], "nombre": nombres[n["id"]], "observado": n["observado"],
                       "papel": papel(n["id"], n["observado"], visibles if n["observado"] else aristas, tratamiento,
                                      resultado, controles)}
                      for n in dag["nodos"]],
            "aristas": aristas, "tratamiento": [tratamiento], "resultado": resultado}


def predicciones(dag):
    """Pares de variables observadas que el grafo da por independientes (solos o
    controlando otras observadas): es lo único que los datos pueden desmentir."""
    aristas = [(a["origen"], a["destino"]) for a in dag["aristas"]]
    vistos = [n["id"] for n in dag["nodos"] if n["observado"]]
    return [(x, y) for x, y in combinations(vistos, 2)
            if (x, y) not in aristas and (y, x) not in aristas
            and any(separados(aristas, x, y, z) for k in range(len(vistos) - 1)
                    for z in combinations([v for v in vistos if v not in (x, y)], k))]


# ── Probabilidad de un efecto importante ────────────────────────────────────
def _normal(z):
    return 0.5 * (1 + erf(z / sqrt(2)))


def probabilidad(efecto, error, importante):
    """P(aumento importante) y P(baja importante), con punto de partida plano y
    escéptico (normal en cero, desvío = importante). Reglas: Integridad,
    docs/CAUSAL_AMPLIACION_PREREGISTRO.md. Devuelve [mínimo, máximo] de los dos."""
    salida = {"sube": [], "baja": []}
    for peso in (1.0, importante ** 2 / (importante ** 2 + error ** 2)):
        media, desvio = peso * efecto, sqrt(peso) * error
        salida["sube"].append(1 - _normal((importante - media) / desvio))
        salida["baja"].append(_normal((-importante - media) / desvio))
    return {k: [round(100 * x, 1) for x in sorted(v)] for k, v in salida.items()}


def importante(es, en, tam_es, tam_en, efecto, error, tam):
    return {"nombre": b(es, en), "tamanio": b(tam_es, tam_en), **probabilidad(efecto, error, tam)}


def fila(es, en, valor, ic=None, control=False, crudo=False):
    return {"nombre": b(es, en), "valor": round(valor, 6), "ic": [round(x, 6) for x in ic] if ic else None,
            "control": control, "crudo": crudo}


def miles(n, idioma):
    return f"{n:,}".replace(",", "." if idioma == "es" else ",")


LOCAL = None


def leer(repo, ruta):
    if LOCAL:
        return json.loads((Path(LOCAL) / repo / ruta).read_text(encoding="utf-8"))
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


def pendiente(dag):
    """Qué tanto se puede desmentir un grafo que todavía no se probó."""
    n = len(predicciones(dag))
    if not n:
        return [b("Este grafo no predice nada que los datos puedan desmentir: todo lo observado está conectado entre sí. "
                  "Sus supuestos no se pueden probar con estos datos.",
                  "This graph predicts nothing that the data could contradict: everything observed is connected. Its "
                  "assumptions cannot be tested with these data.")]
    return [b(f"El grafo predice que {n} pares de variables son independientes. Todavía no se pusieron a prueba.",
              f"The graph predicts that {n} pairs of variables are independent. They have not been tested yet.")]


def _coma(x, dec=1):
    return f"{x:.{dec}f}".replace(".", ",")


def pruebas_puerta(dag, g):
    """Texto de la prueba del grafo de la puerta giratoria contra los datos."""
    pruebas = g["pruebas"]
    if not (pruebas and all(x["contradicho"] for x in pruebas)
            and not any(x.get("cambia_los_confusores_abiertos") for x in pruebas)):
        raise ValueError("cambió la prueba del grafo de la puerta giratoria, hay que revisar los textos")
    total, n, resto = len(predicciones(dag)), len(pruebas), len(predicciones(dag)) - len(pruebas)
    return [
        b(f"El grafo predice {total} pares de variables independientes. Se pudieron probar {n} (la vía de compra frente al "
          f"organismo, el sector y el período, una vez dado el paso) y los datos contradijeron las {n}: cada organismo, sector "
          f"y período tiene su propia costumbre de compra. Los otros {resto} no se pueden desmentir: la tabla cruza todos "
          "los organismos, sectores y períodos. Las flechas que faltaban ya están en el dibujo; no cambian qué hay que "
          "controlar, así que la respuesta no cambia.",
          f"The graph predicts {total} pairs of independent variables. {n} could be tested (the purchase route against agency, "
          f"sector and period, given the move) and the data contradicted all {n}: each agency, sector and period has its own "
          f"purchasing habit. The other {resto} cannot be contradicted: the table crosses every agency, sector and period. "
          "The missing arrows are now in the drawing; they do not change what must be controlled for, so the answer stands.")]


def pruebas_mandato(dag, g):
    """Texto de la prueba del grafo del último año de mandato contra los datos."""
    p = g["pruebas"]
    p1, p2, p3 = (p[k] for k in ("P1_calendario_y_ausencia", "P2_calendario_y_bloque", "P3_bloque_y_ultimo_anio"))
    if not (p2["contradicho"] and p3["contradicho"] and not p1["contradicho"] and 0.01 <= p1["p"] < 0.05):
        raise ValueError("cambió la prueba del grafo del mandato, hay que revisar los textos")
    total = len(predicciones(dag))
    return [
        b(f"El grafo predice {total} pares de variables independientes; 3 se pudieron probar. Dos los contradijeron los datos y una "
          f"quedó al borde (p = {_coma(p1['p'], 3)}). Los senadores a los que se les vence el mandato ya se ausentaban más, "
          "y su bloque también, antes del último año, y el último año cambia la ausencia de su bloque. El cálculo ya compara "
          "a cada senador consigo mismo, así que el resultado no cambia, pero supone que los dos grupos habrían evolucionado igual, "
          "y con tres vencimientos eso no se puede probar. Las dos flechas que faltaban ya están en el dibujo.",
          f"The graph predicts {total} pairs of independent variables; 3 could be tested. The data contradicted two and one was "
          f"borderline (p = {p1['p']:.3f}). Senators whose terms were ending already missed more votes, and so did their bloc, "
          "before the final year, and the final year changes their bloc's absence. The calculation already compares each senator "
          "with themselves, so the result stands, but it assumes both groups would have evolved alike, and with three renewals "
          "that cannot be tested. The two missing arrows are now in the drawing.")]


def dato_oferta_unica(o):
    """Frase sobre la oferta única por organismo (4.512 procesos), para el cuadro de compras."""
    rho, ic = o["spearman"]["rho"], o["spearman"]["ic95"]
    if not (ic[0] < 0 < ic[1]):
        raise ValueError("cambió la oferta única por organismo, hay que revisar los textos")
    n, org, tot = o["lectura"]["con_dato"], o["organismos"], 100 * o["oferta_unica_total"]
    return b(f" Ya se leyeron {miles(n, 'es')} procesos de {org} organismos: {_coma(tot)}% recibió una sola oferta, y la oferta única "
             f"no ordena a los organismos como lo hace el porcentaje de contrataciones directas (Spearman {_coma(rho, 2)}, "
             f"IC 95% de {_coma(ic[0], 2)} a {_coma(ic[1], 2)}), por lo que queda como dato descriptivo y no como componente del IRI.",
             f" {miles(n, 'en')} processes from {org} agencies have now been read: {tot:.1f}% received a single bid, and single bidding "
             f"does not rank agencies the way the share of direct contracting does (Spearman {rho:.2f}, 95% CI {ic[0]:.2f} to "
             f"{ic[1]:.2f}), so it is kept as descriptive data and not as an IRI component.")


def dato_prediccion(q, emb):
    """Frase sobre predecir la oferta unica (pruebas 4 a 8), para el cuadro de compras."""
    t = q["temporal"]
    d1, d2 = t["M1"]["diferencia_ic95"], t["M2"]["diferencia_con_M0"] - t["M1"]["diferencia_con_M0"]
    if not (q["veredictos"]["se_anticipa_con_datos"] and q["veredictos"]["M1_mejora"] and d1[0] > 0 and d2 <= 0.01):
        raise ValueError("cambió la predicción de la oferta única, hay que revisar los textos")
    a0, a1, a2 = t["M0"]["auc"], t["M1"]["auc"], t["M2"]["auc"]
    te = emb["temporal"]
    e1, dif = te["E1"]["auc"], te["E1_menos_M1"]
    if not (emb["veredictos"]["embeddings_mejoran_al_tfidf"] is False and emb["veredictos"]["embeddings_empeoran"] is False
            and not emb["veredictos"]["requisitos_suman_con_embeddings"] and dif["ic95"][0] < 0 < dif["ic95"][1]):
        raise ValueError("cambió la prueba de embeddings, hay que revisar los textos")
    r0, r1 = q["validacion_cruzada"]["M0"]["dentro_de_rubro"]["auc"], q["validacion_cruzada"]["M1"]["dentro_de_rubro"]["auc"]
    return b(f" Con esos procesos también se probó anticipar la oferta única antes de que se presenten las empresas, entrenando con los "
             f"más antiguos y probando con los más recientes: solo con datos (organismo, tipo, rubro, monto, época) el acierto es "
             f"{_coma(a0, 2)} (0,5 es azar); sumando el texto del objeto sube a {_coma(a1, 2)}, y el texto de los requisitos no agrega "
             f"nada más ({_coma(a2, 2)}). Dentro de un mismo rubro, de {_coma(r0, 2)} a {_coma(r1, 2)}. Se usaron palabras sueltas. "
             f"Probando con embeddings de texto (un solo modelo multilingüe pequeño) el acierto es {_coma(e1, 2)}, sin diferencia detectable "
             f"con las palabras sueltas ({_coma(dif['diferencia'], 3)}, de {_coma(dif['ic95'][0], 3)} a {_coma(dif['ic95'][1], 3)}), y sus "
             "resultados dependen de cómo se regularice el modelo. No es una lista de sospechosos: una sola oferta indica poca "
             "competencia, no corrupción.",
             f" Those processes were also used to try to anticipate single bidding before firms apply, training on the older ones and "
             f"testing on the most recent: with data alone (agency, type, category, amount, period) the score is {a0:.2f} (0.5 is chance); "
             f"adding the text of the object raises it to {a1:.2f}, and the text of the requirements adds nothing more ({a2:.2f}). "
             f"Within a single category, from {r0:.2f} to {r1:.2f}. Plain words were used. "
             f"Testing text embeddings (a single small multilingual model) gives {e1:.2f}, with no detectable difference from plain "
             f"words ({dif['diferencia']:.3f}, {dif['ic95'][0]:.3f} to {dif['ic95'][1]:.3f}), and the result depends on how the model is "
             "regularised. It is not a list of suspects: a single bid signals low competition, not corruption.")


def dato_compras_ofertas(c):
    """Frase sobre compulsa vs licitacion privada con las ofertas reales (prueba 9)."""
    o1, o2 = c["O1_oferta_unica"], c["O2_cantidad_de_ofertas"]
    p1, p2 = o1["principal"], o2["principal"]
    if not (o1["veredicto"] == "no concluyente" and p1["ic95"][0] < 0 < p1["ic95"][1] and p2["efecto"] > 0):
        raise ValueError("cambió la prueba con ofertas reales, hay que revisar los textos")
    n, e = c["procesos_en_estratos"], p1["efecto"] * 100
    ic = [100 * x for x in p1["ic95"]]
    return b(f" Con las ofertas realmente presentadas ({miles(n, 'es')} procesos comparables) tampoco se ve que la compulsa abreviada "
             f"reduzca la competencia: la oferta única cambia {_coma(e, 1)} puntos (de {_coma(ic[0], 1)} a {_coma(ic[1], 1)}) y la cantidad de "
             f"ofertas sube, no baja ({_coma(p2['efecto'], 1)}), un resultado que no resiste los controles. Queda sin concluir.",
             f" With the bids actually submitted ({miles(n, 'en')} comparable processes) there is no sign either that the abbreviated "
             f"tender reduces competition: single bidding changes by {e:.1f} points ({ic[0]:.1f} to {ic[1]:.1f}) and the number of "
             f"bids goes up, not down ({p2['efecto']:.1f}), a result that does not survive the cross-checks. It stays inconclusive.")


def pruebas_compras(amp):
    g, h1, h2 = amp["grafo"], amp["H1_recurrente_24m"], amp["H2_adjudicatarios"]
    org, dml = h1["por_grupo"]["nro_saf"], h1["dml"]
    # los textos afirman esto: si una corrida nueva da otra cosa, hay que reescribirlos
    suben = [f for k, v in h1["por_grupo"].items() if k != "nro_saf" for f in v["grupos"]
             if f["efecto"] > 0 and f["p_corregida"] < 0.05]
    if not (g["corregido"]["mismos_confusores_abiertos"] and h1["dml"]["coincide"] and h2["dml"]["coincide"]
            and len(org["destacados"]) == 1 and org["destacados"][0]["efecto"] < 0 and not suben):
        raise ValueError("cambió la ampliación de compras, hay que revisar los textos")
    n, malas, baja = len(g["pruebas"]), g["contradichas"], abs(100 * org["destacados"][0]["efecto"])
    fuera = round(100 * dml["fuera_de_soporte"] / dml["n_total"])
    return [
        b(f"El grafo original era incompleto. Se probaron {n} independencias que predecía y los datos contradijeron {malas}. "
          "Las flechas que faltaban ya están en el dibujo. Hay que controlar lo mismo que antes, así que la respuesta no cambia.",
          f"The original graph was incomplete. {n} independences it predicted were tested and the data contradicted {malas}. "
          "The missing arrows are now in the drawing. The same things have to be controlled for, so the answer stands."),
        b(f"El promedio esconde diferencias. En uno de los {org['organismos']} organismos con datos suficientes, la compulsa "
          f"abreviada va con {str(round(baja, 1)).replace('.', ',')} puntos menos de proveedores conocidos, no más. En ningún "
          "organismo, rubro o período se confirmó un aumento.",
          f"The average hides differences. In one of the {org['organismos']} agencies with enough data, the abbreviated tender "
          f"goes with {round(baja, 1)} points fewer known suppliers, not more. No agency, category or period showed a confirmed "
          "increase."),
        b(f"Un modelo de aprendizaje automático llega a lo mismo. También muestra el límite de fondo: en el {fuera}% de los "
          "procesos la vía era casi segura de antemano, y ahí no hay con quién comparar.",
          f"A machine learning model reaches the same answer. It also shows the underlying limit: in {fuera}% of processes the "
          "route was almost certain beforehand, and there is nothing to compare them with."),
    ]


def cantidad_de_ganadores(h2):
    """La segunda pregunta de compras sí da distinto de cero, con una salvedad."""
    p, r = h2["principal"], h2["regresion"]
    if not (p["ic95"][1] < 0 and r["ic95"][0] < 0 < r["ic95"][1]):
        raise ValueError("cambió la cantidad de proveedores que ganan, hay que revisar los textos")
    e, (lo, hi) = p["efecto"], p["ic95"]
    menos = lambda x: _coma(x, 2).replace("-", "−")  # noqa: E731
    punto = lambda x: f"{x:.2f}".replace("-", "−")  # noqa: E731
    return b(f" En cambio, la cantidad de proveedores que ganan cada proceso sí baja ({menos(e)}; IC 95% de {menos(lo)} a "
             f"{menos(hi)}), aunque una de las comprobaciones no lo confirma.",
             f" The number of suppliers winning each process does go down ({punto(e)}; 95% CI {punto(lo)} to {punto(hi)}), "
             "although one of the cross-checks does not confirm it.")


def compras(d, amp, oferta, prediccion, ofertas, emb):
    h1, h2 = d["H1_recurrente_24m"], d["H2_adjudicatarios"]
    n, total = h1["principal"]["n"], d["muestra"]["adjudicados"]
    pct = lambda e: (100 * e["efecto"], [100 * x for x in e["ic95"]])  # noqa: E731
    return {
        "id": "compras", "sitio": b("Contratos e Integridad", "Contracts and Integrity"),
        "pregunta": b("¿Usar compulsa abreviada en vez de licitación privada favorece a los proveedores conocidos?",
                      "Does using an abbreviated tender instead of a private tender favour known suppliers?"),
        "veredicto": no_concluyente(h1, h2),
        "respuesta": b("No se encontró ese efecto sobre los proveedores conocidos. Al comparar procesos parecidos, del mismo "
                       "organismo, año, rubro y monto, la diferencia no se distingue de cero." + cantidad_de_ganadores(h2)["es"],
                       "No such effect on known suppliers was found. Comparing similar processes (same agency, year, category "
                       "and amount), the difference cannot be told apart from zero." + cantidad_de_ganadores(h2)["en"]),
        "graficos": [
            {"titulo": b("Cambio en la probabilidad de que gane un proveedor de los últimos 24 meses",
                         "Change in the probability that a supplier from the last 24 months wins"), "unidad": PUNTOS,
             "filas": [fila(*SIN_COMPARAR, 100 * h1["sin_ajustar"], crudo=True),
                       fila("Entre procesos parecidos", "Among similar processes", *pct(h1["principal"])),
                       fila("Regresión de contraste", "Cross-check regression", *pct(h1["regresion"])),
                       fila("Aprendizaje automático (contraste)", "Machine learning (cross-check)",
                            *pct(amp["H1_recurrente_24m"]["dml"]))]},
            {"titulo": b("Cambio en la cantidad de proveedores que ganan", "Change in the number of winning suppliers"),
             "unidad": b("proveedores por proceso", "suppliers per process"),
             "filas": [fila(*SIN_COMPARAR, h2["sin_ajustar"], crudo=True),
                       fila("Entre procesos parecidos", "Among similar processes",
                            h2["principal"]["efecto"], h2["principal"]["ic95"]),
                       fila("Regresión de contraste (no lo confirma)", "Cross-check regression (does not confirm it)",
                            h2["regresion"]["efecto"], h2["regresion"]["ic95"]),
                       fila("Aprendizaje automático (contraste)", "Machine learning (cross-check)",
                            amp["H2_adjudicatarios"]["dml"]["efecto"], amp["H2_adjudicatarios"]["dml"]["ic95"])]}],
        "comparables": b(
            f"{miles(n, 'es')} de {miles(total, 'es')} procesos adjudicados tenían con quién compararse: otro del mismo "
            "organismo, año, rubro, modalidad y monto parecido, hecho por la otra vía. La comparación principal habla de "
            "esos, no de todos.",
            f"{miles(n, 'en')} of {miles(total, 'en')} awarded processes had a match: another one from the same agency, "
            "year, category, contract form and similar amount, run through the other route. The main comparison is about "
            "those, not about all of them."),
        "importante": [
            importante("Que gane un proveedor conocido", "A known supplier winning", "5 puntos", "5 points",
                       100 * h1["principal"]["efecto"], 100 * h1["principal"]["error_estandar"], 5),
            importante("Cantidad de proveedores que ganan", "Number of winning suppliers", "0,2 proveedores", "0.2 suppliers",
                       h2["principal"]["efecto"], h2["principal"]["error_estandar"], 0.2)],
        "pruebas": pruebas_compras(amp),
        "experimento": b(
            "Tomar compras que la norma permite hacer por las dos vías y sortear cuál se usa. Con el sorteo, la urgencia "
            "y los vínculos previos quedarían repartidos por igual.",
            "Take purchases that the rules allow through either route and draw lots to decide which one is used. The draw "
            "would spread urgency and prior ties evenly."),
        "dato": b(
            "Cuántas ofertas recibió cada uno de los procesos comparados. Los datos abiertos no lo traen, pero la "
            "página de cada proceso en COMPR.AR sí lo muestra: hay que leerlas de a una. Un trabajo reciente "
            "muestra que el texto de los requisitos ayuda a anticipar la oferta única antes de que se presenten "
            "las empresas (Longobucco y otros, 2026, arXiv:2612.19432, preprint sin revisión de pares)."
            + dato_oferta_unica(oferta)["es"] + dato_prediccion(prediccion, emb)["es"] + dato_compras_ofertas(ofertas)["es"],
            "How many bids each of the compared processes received. The open dataset does not include it, but "
            "each process page on COMPR.AR does show it: the pages have to be read one by one. Recent work shows "
            "that the text of eligibility requirements helps anticipate single bidding before bids are submitted "
            "(Longobucco et al., 2026, arXiv:2612.19432, preprint, not peer reviewed)." + dato_oferta_unica(oferta)["en"] + dato_prediccion(prediccion, emb)["en"] + dato_compras_ofertas(ofertas)["en"]),
        "limites": b(
            "Este análisis no usa cuántas ofertas recibió cada proceso: no está en los datos abiertos de "
            "COMPR.AR, solo en la página de cada uno. Tampoco se observan el tamaño del mercado, la urgencia ni "
            "la captura. Solo se miran los procesos que terminaron adjudicados: si la vía cambia cuáles se "
            "adjudican, la comparación puede quedar sesgada.",
            "This analysis does not use how many bids each process received: it is not in COMPR.AR's open "
            "dataset, only on each process page. Market size, urgency and capture are not observed either. Only awarded "
            "processes are looked at: if the route changes which ones get awarded, the comparison may be biased."),
        "grafo": grafo("compras", d["dag"], "procedimiento", "recurrencia", d["dag"]["ajuste"]),
        "enlaces": {**enlaces("Integridad", "CAUSAL_COMPRAS", "compras"),
                    "ampliacion": WEB.format(repo="Integridad", ruta="docs/CAUSAL_AMPLIACION.md")}}


def puerta(d, g):
    f = lambda es, en, k: fila(es, en, d[k]["efecto"]["efecto"], d[k]["efecto"]["ic95"])  # noqa: E731
    crudo = lambda es, en, k: fila(es, en, d[k]["media_despues"] - d[k]["media_antes"], crudo=True)  # noqa: E731
    imp = lambda es, en, k, tam: importante(es, en, f"{tam} puntos", f"{tam} points",  # noqa: E731
                                            d[k]["efecto"]["efecto"], d[k]["efecto"]["error_estandar"], tam)
    pares = {k: d[k]["pares_tratados"] for k in ("E_participacion", "E_no_abierto", "S_participacion")}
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
        "graficos": [{"titulo": b(*titulo), "unidad": PUNTOS, "filas": [
            crudo("Solo antes y después", "Plain before and after", k),
            f("Frente a los demás sectores y organismos", "Against other sectors and agencies", k)]} for k, titulo in (
                ("E_participacion", ("Entrada: cambio en la participación del sector", "Entry: change in the sector's share")),
                ("E_no_abierto", ("Entrada: cambio en las compras por vías no abiertas",
                                  "Entry: change in purchases through non-open routes")),
                ("S_participacion", ("Salida: cambio en la participación del sector", "Exit: change in the sector's share")))],
        "comparables": b(
            f"{d['pasos']['utilizables']} de {d['pasos']['pasos']} pasos declarados se pudieron ubicar en un organismo y un "
            f"sector con datos de compras. Con eso se estudian {pares['E_participacion']} pares de organismo y sector en las "
            f"entradas ({pares['E_no_abierto']} para las vías no abiertas) y {pares['S_participacion']} en las salidas.",
            f"{d['pasos']['utilizables']} of {d['pasos']['pasos']} declared moves could be matched to an agency and a sector "
            f"with purchase data. That leaves {pares['E_participacion']} agency-sector pairs for entries "
            f"({pares['E_no_abierto']} for non-open routes) and {pares['S_participacion']} for exits."),
        "importante": [imp("Entrada: compras por vías no abiertas", "Entry: purchases through non-open routes", "E_no_abierto", 10),
                       imp("Salida: participación del sector", "Exit: sector share", "S_participacion", 5)],
        "sin_importante": b("No se calcula para la participación en las entradas: las compras ya venían subiendo antes del paso "
                            "y la cuenta saldría corrida.",
                            "It is not computed for the sector share in entries: purchases were already rising before the move, "
                            "so the figure would be biased."),
        "pruebas": pruebas_puerta(d["dag"], g),
        "experimento": b(
            "No se puede sortear quién cambia de trabajo. Sí se puede sortear en qué organismos una unidad externa revisa las "
            "compras al sector de origen: si ahí bajan más que en el resto, había un favor.",
            "Who changes jobs cannot be drawn by lot. What can be drawn is which agencies get an external review of purchases "
            "from the sector of origin: if they fall more there than elsewhere, there was a favour."),
        "dato": b("El CUIT de la empresa de la que viene o a la que va cada persona, para mirar la empresa y no todo el sector.",
                  "The tax ID of the firm each person comes from or goes to, to look at the firm and not at the whole sector."),
        "limites": b("Se mide el sector completo, así que un favor a una sola empresa se diluye y no queda descartado. "
                     "Un paso declarado no es una infracción.",
                     "The whole sector is measured, so a favour to a single firm is diluted and is not ruled out. "
                     "A declared move is not a violation."),
        "grafo": grafo("puerta", d["dag"], "paso", "favor", d["dag"]["ajuste"]),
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
        "experimento": b("No hace falta: es una cuenta, no una estimación.", "None is needed: it is a calculation, not an estimate."),
        "dato": b("Ninguno para esta cuenta. Para saber por qué no se actualizó el presupuesto, las metas fiscales de cada norma.",
                  "None for this calculation. To know why the budget was not updated, the fiscal targets behind each instrument."),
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
                          fila("Resto del año, sin comparar parecidos", "Rest of the year, without matching similar cases",
                               g1["sin_ajustar"]["perdida"], g1["sin_ajustar"]["ic95"], crudo=True),
                          f("Resto del año", "Rest of the year", g1["efecto"]),
                          fila("Tres meses siguientes, sin comparar parecidos",
                               "Next three months, without matching similar cases",
                               g2["sin_ajustar"]["perdida"], g2["sin_ajustar"]["ic95"], crudo=True),
                          f("Tres meses siguientes", "Next three months", g2["efecto"]),
                          f("Control: tres meses anteriores (debía dar cero)", "Check: previous three months (should be zero)",
                            g2["control_falso"], control=True)]}],
        "limites": b("Junta todas las normas, sin distinguir cuál hizo cada recorte. No se observan la prioridad política ni "
                     "los planes ya cancelados.",
                     "It pools all legal instruments, without telling which one made each cut. Political priority and already "
                     "cancelled plans are not observed."),
        "comparables": b(
            f"{g1['efecto']['recortados']} de {d['muestra']['recortes']} recortes tenían con quién compararse: programas con un "
            f"ritmo de gasto parecido en el mismo mes ({miles(g1['efecto']['casos'] - g1['efecto']['recortados'], 'es')} casos).",
            f"{g1['efecto']['recortados']} of {d['muestra']['recortes']} cuts had a match: programmes with a similar spending "
            f"pace in the same month ({miles(g1['efecto']['casos'] - g1['efecto']['recortados'], 'en')} cases)."),
        "importante": [],
        "sin_importante": b("No se calcula: la prueba de control ya mostró que la diferencia existía antes del recorte, y la cuenta "
                            "saldría corrida.",
                            "It is not computed: the check already showed that the gap existed before the cut, so the figure would "
                            "be biased."),
        "pruebas": pendiente(d["dag"]),
        "experimento": b(
            "Cuando haya que recortar, sortear entre programas con el mismo ritmo de gasto cuáles se recortan primero y cuáles "
            "unos meses después.",
            "When cuts are needed, draw lots among programmes with the same spending pace to decide which are cut first and "
            "which a few months later."),
        "dato": b("El motivo de cada recorte y las cuotas de pago que Hacienda asigna a cada programa.",
                  "The reason for each cut and the payment quotas that the Treasury assigns to each programme."),
        "grafo": grafo("gasto", d["dag"], "recorte", "gasto", ("ritmo", "programa")), "enlaces": enlaces("Ajuste", "CAUSAL_GASTO", "gasto")}


def mandato(d, g):
    v, medias = d["muestra"]["vencimientos"], d["medias"]
    vencen, siguen = sum(x["senadores_que_vencen"] for x in v), sum(x["senadores_comparacion"] for x in v)
    dias = sum(x["dias_antes"] + x["dias_ultimo_anio"] for x in v)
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
                          fila("Solo los que terminan: último año menos el anterior",
                               "Only those finishing: final year minus the previous one",
                               medias["vencen_ultimo"] - medias["vencen_antes"], crudo=True),
                          fila("Frente a los demás senadores", "Against all other senators",
                               d["efecto"]["efecto"], d["efecto"]["ic95"]),
                          fila("Mismo partido y mismo día", "Same party and same day",
                               d["mismo_partido_y_dia"]["efecto"], d["mismo_partido_y_dia"]["ic95"])]}],
        "limites": b("Son 34 días de sesión: la fuente no tiene todas las votaciones. \"Ausente\" incluye licencias y misiones "
                     "oficiales. Ningún senador se nombra ni se puntúa.",
                     "It covers 34 session days: the source does not have every vote. \"Absent\" includes leave and official "
                     "missions. No senator is named or scored."),
        "comparables": b(
            f"{vencen} mandatos que vencían contra {siguen} que seguían, en {dias} días de sesión y tres vencimientos: "
            "2017, 2019 y 2025.",
            f"{vencen} terms that were ending against {siguen} that continued, over {dias} session days and three renewals: "
            "2017, 2019 and 2025."),
        "importante": [importante("Ausencias en el último año", "Absences in the final year", "10 puntos", "10 points",
                                  d["efecto"]["efecto"], d["efecto"]["error_estandar"], 10)],
        "pruebas": pruebas_mandato(d["dag"], g),
        "experimento": b(
            "Ya ocurrió algo parecido: en 2001 se renovó todo el Senado y un sorteo decidió qué mandatos duraban 2, 4 o 6 años. "
            "Dal Bó y Rossi (2011) lo usaron para medir el esfuerzo de los legisladores.",
            "Something similar already happened: in 2001 the whole Senate was renewed and a draw decided which terms lasted 2, 4 "
            "or 6 years. Dal Bó and Rossi (2011) used it to measure legislators' effort."),
        "dato": b("La asistencia de cada votación de 2001 a 2007 y el motivo de cada ausencia.",
                  "Attendance at every vote from 2001 to 2007 and the reason for each absence."),
        "grafo": grafo("mandato", d["dag"], "ultimo_anio", "ausencia", ("senador", "dia", "calendario")),
        "enlaces": enlaces("monitor_legistativo_senadores", "CAUSAL_MANDATO", "mandato")}


def armar() -> dict:
    return {"actualizado": date.today().isoformat(), "analisis": [
        compras(leer("Integridad", "data/causal/compras.json"), leer("Integridad", "data/causal/compras_ampliacion.json"),
                leer("Integridad", "data/referencia/oferta_unica_organismos_100.json"),
                leer("Integridad", "data/referencia/prediccion_oferta_unica.json"),
                leer("Integridad", "data/causal/compras_ofertas.json"),
                leer("Integridad", "data/referencia/prediccion_embeddings.json")),
        puerta(leer("Integridad", "data/causal/puerta_giratoria.json"),
               leer("Integridad", "data/causal/puerta_giratoria_grafo.json")),
        ajuste(leer("Ajuste", "data/causal/ajuste.json")),
        gasto(leer("Ajuste", "data/causal/gasto.json")),
        mandato(leer("monitor_legistativo_senadores", "data/causal/mandato.json"),
                leer("monitor_legistativo_senadores", "data/causal/mandato_grafo.json")),
    ], "no_estimables": NO_ESTIMABLES}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--local", help="carpeta con los repos, para ver un análisis antes de publicarlo")
    LOCAL = p.parse_args().local
    SALIDA.write_text(json.dumps(armar(), ensure_ascii=False, indent=1), encoding="utf-8")
    print("->", SALIDA)
