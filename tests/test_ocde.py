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


def test_usa_el_ultimo_registro_de_cada_pais():
    csv_ = ("REF_AREA,MEASURE,UNIT_MEASURE,DD_DIM,TIME_PERIOD,OBS_VALUE\n"
            "ARG,PII_1,PT_SCR_POS_MAX,_T,2025,10\n"
            "AUT,PII_1,PT_SCR_POS_MAX,_T,2025,Not available\n"   # sin dato hoy: no entra
            "AUT,PII_1,PT_SCR_POS_MAX,_T,2022,90\n"
            "CHL,PII_1,PT_SCR_POS_MAX,_T,2022,40\n")             # sin registro 2025: vale 2022
    assert _script().procesar(csv_)["PII_1"] == {"ar": 10.0, "anio": "2025", "ocde": 40.0, "n": 1}


def test_las_cifras_oficiales_mandan_mientras_la_api_no_cambie():
    import main
    base = {"ar": 71.0, "anio": "2023", "ocde": 46.61, "n": 38}
    oficial = {"ar": 71.43, "ocde": 46.62, "api": {"ar": 71.0, "ocde": 46.61}}
    assert main._fila_ocde(base, oficial) == {**base, "ar": 71.43, "ocde": 46.62, "oficial": True}
    assert main._fila_ocde({**base, "ocde": 50.0}, oficial) == {**base, "ocde": 50.0, "oficial": False}
    assert main._fila_ocde(base, None)["oficial"] is False


def test_la_media_publicada_es_la_de_los_csv_de_la_ocde():
    from fastapi.testclient import TestClient
    import main
    filas = {f["codigo"]: f for f in TestClient(main.app).get("/ocde.json").json()["filas"]}
    assert filas["PII_3131"]["ocde"] == 70.76 and filas["PII_31310"]["ocde"] == 86.73
    assert filas["PII_131"]["ar"] == 71.43 and sum(f["oficial"] for f in filas.values()) == 23


def test_dato_pendiente_conserva_el_anterior():
    csv_ = ("REF_AREA,MEASURE,UNIT_MEASURE,DD_DIM,TIME_PERIOD,OBS_VALUE\n"
            "ARG,PII_1,PT_SCR_POS_MAX,_T,2025,10\n"
            "JPN,PII_1,PT_SCR_POS_MAX,_T,2022,56\n"
            "JPN,PII_1,PT_SCR_POS_MAX,_T,2025,Data pending\n")
    assert _script().procesar(csv_)["PII_1"]["ocde"] == 56.0


def test_el_grafico_ordena_por_brecha_y_omite_lo_que_no_se_compara():
    import shutil
    import subprocess
    import pytest
    if not shutil.which("node"):
        pytest.skip("sin node")
    html = (RAIZ / "ocde.html").read_text(encoding="utf-8")
    funcion = re.search(r"function puntos\(filas\) \{.*?\n\}", html, re.S).group(0)
    filas = [{"c": "a", "ar": 90, "ocde": 50}, {"c": "b", "ar": None, "ocde": 50},
             {"c": "c", "ar": 0, "ocde": 35}, {"c": "d", "ar": 10, "ocde": None}]
    js = funcion + f"\nprocess.stdout.write(JSON.stringify(puntos({json.dumps(filas)}).map(f => [f.c, f.brecha])))"
    r = subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True)
    assert json.loads(r.stdout) == [["c", -35], ["a", 40]]


def test_los_manuales_explican_la_pagina_ocde():
    for nombre, enlace in (("manual.html", "/ocde"), ("manual_en.html", "/ocde?lang=en")):
        s = (RAIZ / nombre).read_text(encoding="utf-8")
        assert 'href="#ocde"' in s and 'id="ocde"' in s and f'href="{enlace}"' in s
        assert [int(n) for n in re.findall(r"<h2>(\d+)\.", s)] == list(range(1, 13))


def test_el_grafico_enlaza_los_monitores_y_la_pagina_cita_sus_fuentes():
    html = (RAIZ / "ocde.html").read_text(encoding="utf-8")
    grafico = re.search(r"function grafico\(filas\) \{.*?\n\}", html, re.S).group(0)
    assert "enlaces(f.monitores)" in grafico
    assert 'id="que-mide"' in html and 'id="referencias"' in html
    assert "https://legalinstruments.oecd.org/en/instruments/OECD-LEGAL-0435" in html
    assert "https://oecd-public-integrity-indicators.org/" in html


def test_los_datos_traen_todos_los_sitios_para_las_referencias():
    from fastapi.testclient import TestClient
    import main
    d = TestClient(main.app).get("/ocde.json").json()
    assert len(d["sitios"]) == 11 and all(s["url"].startswith("https://") for s in d["sitios"])
