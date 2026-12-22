"""Baja los Public Integrity Indicators de la OCDE y escribe ocde.json.

La API no publica el promedio OCDE: se calcula acá con los países miembros que
tienen dato, como lo hace la OCDE: cuenta el último registro de cada país (si
dice «sin dato» el país no entra; si está pendiente, vale el anterior). Los puntajes de la API vienen redondeados. Solo reescribe
el archivo si algún valor cambió. Uso: python scripts/ocde_actualizar.py
"""
import csv
import io
import json
import sys
import urllib.request
from datetime import date
from pathlib import Path

API = ("https://sdmx.oecd.org/public/rest/data/OECD.GOV.PSI,DSD_PII@DF_PUBLIC_INTEGRITY,"
       "/all?format=csvfile")
SALIDA = Path(__file__).resolve().parent.parent / "ocde.json"
MIEMBROS = set("""AUS AUT BEL CAN CHL COL CRI CZE DNK EST FIN FRA DEU GRC HUN ISL IRL ISR ITA JPN
KOR LVA LTU LUX MEX NLD NZL NOR POL PRT SVK SVN ESP SWE CHE TUR GBR USA""".split())


def _numero(texto):
    try:
        return float(texto)
    except ValueError:  # «Not tracking», «Not available»
        return None


def procesar(texto_csv: str) -> dict:
    """{código: {ar, anio, ocde, n}} para los indicadores que Argentina tiene listados."""
    valores = {}
    for f in csv.DictReader(io.StringIO(texto_csv)):
        if f["UNIT_MEASURE"] != "PT_SCR_POS_MAX" or f["DD_DIM"] != "_T":
            continue  # las demás filas son el detalle criterio por criterio
        if f["OBS_VALUE"] == "Data pending":
            continue
        clave = (f["REF_AREA"], f["MEASURE"])
        if clave not in valores or f["TIME_PERIOD"] > valores[clave][1]:
            valores[clave] = (_numero(f["OBS_VALUE"]), f["TIME_PERIOD"])
    salida = {}
    for (area, medida), (valor, anio) in sorted(valores.items()):
        if area != "ARG":
            continue
        ocde = [v for (a, m), (v, _) in valores.items() if m == medida and a in MIEMBROS and v is not None]
        salida[medida] = {"ar": valor, "anio": anio,
                          "ocde": round(sum(ocde) / len(ocde), 2) if ocde else None, "n": len(ocde)}
    return salida


def main() -> int:
    pedido = urllib.request.Request(API, headers={"User-Agent": "mapa-transparencia"})
    with urllib.request.urlopen(pedido, timeout=200) as r:
        indicadores = procesar(r.read().decode("utf-8-sig"))
    if len(indicadores) < 40:
        print(f"La API devolvió solo {len(indicadores)} indicadores: no se toca ocde.json", file=sys.stderr)
        return 1
    if SALIDA.exists() and json.loads(SALIDA.read_text(encoding="utf-8"))["indicadores"] == indicadores:
        print("Sin cambios")
        return 0
    datos = {"consultado": date.today().isoformat(), "fuente": API, "indicadores": indicadores}
    SALIDA.write_text(json.dumps(datos, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"Actualizado: {len(indicadores)} indicadores")
    return 0


if __name__ == "__main__":
    sys.exit(main())
