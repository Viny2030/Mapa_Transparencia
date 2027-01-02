"""Baja COMPR.AR (compras de bienes y servicios) y escribe comprar.json.

Señales para revisar, por organismo, sobre licitaciones y concursos de los
últimos tres ejercicios:
- proveedor que más gana: % de los procesos adjudicados que se lleva uno solo;
- por encima del estimado: % de procesos adjudicados por más del 120 % del
  monto estimado.
No prueban colusión. Solo se publican conteos: ni nombres ni CUIT de empresas.
Uso: python scripts/comprar_actualizar.py
"""
import csv
import io
import json
import sys
import urllib.request
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

BASE = "https://infra.datos.gob.ar/catalog/jgm/dataset/4/distribution/"
ARCHIVOS = {
    "convocatorias": "4.21/download/Convocatorias.csv",
    "adjudicaciones": "4.22/download/Adjudicaciones.csv",
}
FUENTE = "https://datos.gob.ar/dataset/jgm-sistema-contrataciones-electronicas"
SALIDA = Path(__file__).resolve().parent.parent / "comprar.json"

COMPETITIVOS = {"Licitacion Pública", "Licitacion Privada", "Concurso Público", "Concurso Privado"}
EJERCICIOS = 3          # ventana: el último ejercicio con datos y los dos anteriores
MIN_PROCESOS = 30       # por organismo, para mostrar un porcentaje
UMBRAL_ESTIMADO = 1.2   # adjudicado / estimado
RAZON_MAXIMA = 20       # por encima de esto se toma como error de carga
MIN_FILAS = 150_000     # menos adjudicaciones que esto es una descarga incompleta


def leer(texto: str):
    return csv.DictReader(io.StringIO(texto, newline=""), delimiter=";")


def _numero(texto: str) -> float:
    try:
        return float(texto.replace(",", "."))
    except ValueError:
        return 0.0


def _pct(parte: int, total: int) -> float | None:
    return round(100 * parte / total, 1) if total else None


def procesar(textos: dict[str, str]) -> dict:
    # El monto estimado viene con dos decimales implícitos: 38790000 son 387.900,00
    estimado = {f["Número Procedimiento"]: _numero(f["Monto Estimado"]) / 100
                for f in leer(textos["convocatorias"])}

    filas_totales, compras = 0, []
    for f in leer(textos["adjudicaciones"]):
        filas_totales += 1
        if (f["Tipo de Operación"] == "Proceso de Compra" and f["Tipo"] == "Original"
                and f["Tipo de Procedimiento"] in COMPETITIVOS and f["Ejercicio"].isdigit()):
            compras.append(f)
    ultimo = max((int(f["Ejercicio"]) for f in compras), default=0)
    ventana = [str(a) for a in range(ultimo - EJERCICIOS + 1, ultimo + 1)]

    nombres, procesos = {}, defaultdict(set)
    proveedores, monto, monedas = defaultdict(set), Counter(), defaultdict(set)
    for f in compras:
        if f["Ejercicio"] not in ventana:
            continue
        saf, p = f["Nro SAF"], f["Número Procedimiento"]
        nombres[saf] = f["Descripcion SAF"].strip()
        procesos[saf].add(p)
        proveedores[saf, p].add(f["CUIT"].strip())
        monto[saf, p] += _numero(f["Monto"])
        monedas[saf, p].add(f["Moneda"])

    filas, total_comparables, total_encima = [], 0, 0
    for saf, ps in procesos.items():
        ganados = Counter(c for p in ps for c in proveedores[saf, p])
        razones = [monto[saf, p] / estimado[p] for p in ps
                   if estimado.get(p, 0) > 1 and monedas[saf, p] == {"Peso Argentino"}]
        razones = [r for r in razones if 0 < r <= RAZON_MAXIMA]
        encima = sum(r > UMBRAL_ESTIMADO for r in razones)
        total_comparables += len(razones)
        total_encima += encima
        if len(ps) < MIN_PROCESOS:
            continue
        filas.append({
            "organismo": nombres[saf],
            "procesos": len(ps),
            "pct_proveedor_principal": _pct(ganados.most_common(1)[0][1], len(ps)),
            "comparables": len(razones),
            "pct_sobre_estimado": _pct(encima, len(razones)) if len(razones) >= MIN_PROCESOS else None,
        })
    filas.sort(key=lambda f: (-f["pct_proveedor_principal"], f["organismo"]))

    return {
        "ejercicios": ventana,
        "umbrales": {"procesos": MIN_PROCESOS, "estimado": UMBRAL_ESTIMADO, "razon_maxima": RAZON_MAXIMA},
        "cobertura": {
            "filas": filas_totales,
            "procesos": sum(len(ps) for ps in procesos.values()),
            "organismos": len(procesos),
            "organismos_mostrados": len(filas),
        },
        "sobre_estimado": {"casos": total_encima, "total": total_comparables,
                           "pct": _pct(total_encima, total_comparables)},
        "organismos": filas,
    }


def _bajar(url: str) -> str:
    pedido = urllib.request.Request(url, headers={"User-Agent": "mapa-transparencia"})
    with urllib.request.urlopen(pedido, timeout=600) as r:
        return r.read().decode("utf-8-sig")


def main() -> int:
    datos = procesar({n: _bajar(BASE + ruta) for n, ruta in ARCHIVOS.items()})
    if datos["cobertura"]["filas"] < MIN_FILAS or not datos["organismos"]:
        print("La descarga vino incompleta: no se toca comprar.json", file=sys.stderr)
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
