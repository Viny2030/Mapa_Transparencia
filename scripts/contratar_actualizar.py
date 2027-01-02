"""Baja los datos de CONTRAT.AR (obra pública) y escribe contratar.json.

Calcula señales para revisar: oferente único y oferentes que nunca ganan, por
organismo. No prueban colusión. Solo se publican conteos: ni nombres ni CUIT de
empresas. Solo reescribe el archivo si algo cambió.
Uso: python scripts/contratar_actualizar.py
"""
import csv
import io
import json
import sys
import urllib.request
from collections import Counter, defaultdict
from datetime import date
from itertools import combinations
from pathlib import Path

BASE = "https://infra.datos.gob.ar/catalog/jgm/dataset/30/distribution/"
ARCHIVOS = {
    "procedimientos": "30.1/download/procedimientos.csv",
    "ofertas": "30.3/download/ofertas.csv",
    "contratos": "30.4/download/contratos.csv",
    "actas": "30.8/download/actas-apertura.csv",
}
FUENTE = "https://datos.gob.ar/dataset/contratar-contrataciones-y-concesiones-de-obras-publicas-servicios-publicos-y-licencias"
SALIDA = Path(__file__).resolve().parent.parent / "contratar.json"

# Borradores y eliminadas: sin ellas la cantidad de oferentes coincide con las actas
EXCLUIDAS = {"Eliminada", "Guardada"}
ADJUDICADOS = {"Adjudicado", "Con Documento Contractual"}
MIN_ADJUDICADOS = 10    # procesos por organismo para mostrar un porcentaje
MIN_PARTICIPACIONES = 5  # para contar a un oferente que nunca gana
MIN_PAR = 5              # procesos comparables para mirar si dos oferentes se alternan
MIN_PROCESOS = 500       # menos que esto es una descarga incompleta


def leer(texto: str) -> list[dict]:
    return list(csv.DictReader(io.StringIO(texto, newline=""), delimiter=";"))


def _pct(parte: int, total: int) -> float | None:
    return round(100 * parte / total, 1) if total else None


def procesar(textos: dict[str, str]) -> dict:
    procesos = {f["proceso_numero"]: f for f in leer(textos["procedimientos"])}
    oferentes = defaultdict(set)
    for f in leer(textos["ofertas"]):
        if f["desestimada_si_no"] not in EXCLUIDAS and f["proceso_numero"] in procesos:
            oferentes[f["proceso_numero"]].add(f["oferente_cuit"].strip())
    ganadores = defaultdict(set)
    for f in leer(textos["contratos"]):
        if f["proceso_numero"] and f["contratista_cuit"].strip():
            ganadores[f["proceso_numero"]].add(f["contratista_cuit"].strip())
    actas = defaultdict(set)
    for f in leer(textos["actas"]):
        if f["proceso_numero"]:
            actas[f["proceso_numero"]].add(f["id_oferta"])

    organismo = {p: procesos[p]["organismo_nombre"].strip() for p in oferentes}
    adjudicados = [p for p in oferentes if procesos[p]["proceso_estado"] in ADJUDICADOS]
    # para saber quién no ganó, el ganador tiene que figurar entre los oferentes
    con_ganador = [p for p in oferentes if ganadores.get(p, set()) & oferentes[p]]

    participa, gana, alguna_vez = Counter(), Counter(), set()
    pares = Counter()
    for p in con_ganador:
        alguna_vez |= ganadores[p]
        for c in oferentes[p]:
            participa[organismo[p], c] += 1
            gana[organismo[p], c] += c in ganadores[p]
        for a, b in combinations(sorted(oferentes[p]), 2):
            if (a in ganadores[p]) != (b in ganadores[p]):
                pares[organismo[p], a, b] += 1

    filas = []
    for nombre in sorted(set(organismo.values())):
        adj = [p for p in adjudicados if organismo[p] == nombre]
        unicos = sum(len(oferentes[p]) == 1 for p in adj)
        frecuentes = [c for (o, c), n in participa.items() if o == nombre and n >= MIN_PARTICIPACIONES]
        suficiente = len(adj) >= MIN_ADJUDICADOS
        filas.append({
            "organismo": nombre,
            "adjudicados": len(adj),
            "un_oferente": unicos,
            "pct_un_oferente": _pct(unicos, len(adj)) if suficiente else None,
            "oferentes_frecuentes": len(frecuentes),
            "frecuentes_sin_ganar": sum(gana[nombre, c] == 0 for c in frecuentes),
        })
    filas.sort(key=lambda f: (f["pct_un_oferente"] is None, -(f["pct_un_oferente"] or 0), -f["adjudicados"]))

    unicos = sum(len(oferentes[p]) == 1 for p in adjudicados)
    comparables = [p for p in oferentes if p in actas]
    anios = Counter("20" + p[-2:] for p in procesos if p[-2:].isdigit())
    return {
        "umbrales": {"adjudicados": MIN_ADJUDICADOS, "participaciones": MIN_PARTICIPACIONES, "par": MIN_PAR},
        "cobertura": {
            "procesos": len(procesos),
            "con_ofertas": len(oferentes),
            "adjudicados": len(adjudicados),
            "adjudicados_sin_ganador": sum(not (ganadores.get(p, set()) & oferentes[p]) for p in adjudicados),
            "comparados_con_actas": len(comparables),
            "coinciden_con_actas": sum(len(oferentes[p]) == len(actas[p]) for p in comparables),
            "procesos_por_anio": dict(sorted(anios.items())),
        },
        "un_oferente": {"casos": unicos, "total": len(adjudicados), "pct": _pct(unicos, len(adjudicados))},
        "rotacion": {"pares_evaluables": sum(n >= MIN_PAR for n in pares.values()),
                     "max_procesos_por_par": max(pares.values(), default=0)},
        "organismos": filas,
    }


def _bajar(url: str) -> str:
    pedido = urllib.request.Request(url, headers={"User-Agent": "mapa-transparencia"})
    with urllib.request.urlopen(pedido, timeout=200) as r:
        return r.read().decode("utf-8-sig")


def main() -> int:
    datos = procesar({n: _bajar(BASE + ruta) for n, ruta in ARCHIVOS.items()})
    if datos["cobertura"]["procesos"] < MIN_PROCESOS or not datos["un_oferente"]["total"]:
        print("La descarga vino incompleta: no se toca contratar.json", file=sys.stderr)
        return 1
    if SALIDA.exists():
        previo = json.loads(SALIDA.read_text(encoding="utf-8"))
        previo.pop("consultado"), previo.pop("fuente")
        if previo == datos:
            print("Sin cambios")
            return 0
    datos = {"consultado": date.today().isoformat(), "fuente": FUENTE, **datos}
    SALIDA.write_text(json.dumps(datos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"Actualizado: {len(datos['organismos'])} organismos")
    return 0


if __name__ == "__main__":
    sys.exit(main())
