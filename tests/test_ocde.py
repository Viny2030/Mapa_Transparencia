"""Tabla comparativa OCDE (/ocde): datos de la API, correspondencia y página."""
import importlib.util
import json
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def _script():
    spec = importlib.util.spec_from_file_location("ocde_actualizar", RAIZ / "scripts" / "ocde_actualizar.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _json(nombre):
    return json.loads((RAIZ / nombre).read_text(encoding="utf-8"))


CSV = """REF_AREA,MEASURE,UNIT_MEASURE,DD_DIM,TIME_PERIOD,OBS_VALUE
ARG,PII_3137,PT_SCR_POS_MAX,_T,2025,0
AUT,PII_3137,PT_SCR_POS_MAX,_T,2025,20
CHL,PII_3137,PT_SCR_POS_MAX,_T,2022,80
BRA,PII_3137,PT_SCR_POS_MAX,_T,2025,100
ARG,PII_3137,PO,DD,2025,1
ARG,PII_31312,PT_SCR_POS_MAX,_T,2025,Not tracking
AUT,PII_31312,PT_SCR_POS_MAX,_T,2025,90
"""


def test_promedia_solo_miembros_y_solo_puntajes():
    r = _script().procesar(CSV)
    assert r["PII_3137"] == {"ar": 0.0, "anio": "2025", "ocde": 50.0, "n": 2}


def test_dato_ausente_queda_vacio_no_cero():
    r = _script().procesar(CSV)
    assert r["PII_31312"]["ar"] is None and r["PII_31312"]["ocde"] == 90.0


def test_cada_indicador_publicado_tiene_nombre_y_principio():
    datos, mapa = _json("ocde.json")["indicadores"], _json("ocde_mapa.json")["indicadores"]
    assert len(datos) >= 40 and set(datos) <= set(mapa)
    sitios = {s["id"] for s in _json("frescura/sitios.json")["sitios"]}
    for codigo, f in mapa.items():
        assert f["es"] and f["en"], codigo
        assert f["principio"] in range(1, 14) or f["principio"] is None, codigo
        assert set(f["monitores"]) <= sitios, codigo
        assert (f["relacion"] in ("directa", "parcial")) == bool(f["monitores"]), codigo
        if f["monitores"]:
            assert f["aporte_es"] and f["aporte_en"], codigo


def test_la_pagina_y_sus_datos_se_sirven():
    from fastapi.testclient import TestClient
    import main
    c = TestClient(main.app)
    assert c.get("/ocde").status_code == 200
    d = c.get("/ocde.json").json()
    fila = next(f for f in d["filas"] if f["codigo"] == "PII_3137")
    assert fila["monitores"] == [] and fila["ar"] == 0
    assert any(f["monitores"] and f["monitores"][0]["url"].startswith("https://") for f in d["filas"])
    assert d["sin_indicador"]
    assert 'href="/ocde"' in c.get("/").text and 'href="/ocde?lang=en"' in c.get("/en").text


def test_la_pagina_esta_en_dos_idiomas():
    html = (RAIZ / "ocde.html").read_text(encoding="utf-8")
    es, en = (set(re.findall(r"(\w+): '", b)) for b in re.findall(r"(?:es|en): \{(.*?)\n  \}", html, re.S))
    assert es == en and es
