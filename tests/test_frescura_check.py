"""scripts/frescura_check.py — alarma central de frescura (sin red)."""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))

import frescura_check as fc  # noqa: E402

FICHA = {
    "formato": "frescura/1", "sitio": "senadores",
    "datos": [
        {"id": "nomina", "dato": "Nómina", "estado": "al_dia"},
        {"id": "dieta", "dato": "Dieta (recibo oficial)", "estado": "atrasado_contenido",
         "periodo": "recibo de Enero 2026", "dias_desde_periodo": 279, "fuente": "senado.gob.ar"},
        {"id": "comisiones", "dato": "Comisiones", "estado": "atrasado_tecnico", "dias_desde_carga": 9},
    ],
}


def fake_get(respuestas):
    def get(url, timeout=None):
        return respuestas.get(url, (404, "text/html", b""))
    return get


def test_sitio_con_ficha_separa_tecnicas_y_contenido():
    get = fake_get({"https://s.example/api/frescura": (200, "application/json", json.dumps(FICHA).encode())})
    r = fc.revisar_sitio({"id": "s", "nombre": "S", "url": "https://s.example/"}, get=get)
    assert r["responde"] and r["con_ficha"]
    assert r["al_dia"] == 1
    assert [f["dato"] for f in r["contenido"]] == ["Dieta (recibo oficial)"]
    assert [f["dato"] for f in r["tecnicas"]] == ["Comisiones"]


def test_sitio_sin_ficha_solo_controla_que_responda():
    ok = fc.revisar_sitio({"id": "a", "nombre": "A", "url": "https://a.example/"},
                          get=fake_get({"https://a.example/": (200, "text/html", b"<html>")}))
    assert ok["responde"] and not ok["con_ficha"] and not ok["tecnicas"]
    caido = fc.revisar_sitio({"id": "b", "nombre": "B", "url": "https://b.example/"},
                             get=fake_get({"https://b.example/": (0, "timed out", b"")}))
    assert not caido["responde"]
    assert caido["tecnicas"][0]["dato"] == "Sitio" and "no responde" in caido["tecnicas"][0]["nota"]


def test_informe_lista_las_dos_alarmas_por_separado():
    get = fake_get({"https://s.example/api/frescura": (200, "application/json", json.dumps(FICHA).encode())})
    r = fc.revisar_sitio({"id": "s", "nombre": "SENADORES", "url": "https://s.example/"}, get=get)
    md = fc.informe_md([r], "2026-11-06 12:00 UTC")
    assert "**1 alarmas técnicas** · **1 alarmas de contenido**" in md
    tec, con = md.split("## 🟡")
    assert "Comisiones" in tec and "última carga hace 9 días" in tec
    assert "Dieta (recibo oficial)" in con and "hace 279 días" in con


def test_conserva_las_filas_y_muestra_la_nota():
    get = fake_get({"https://s.example/api/frescura": (200, "application/json", json.dumps(FICHA).encode())})
    r = fc.revisar_sitio({"id": "s", "nombre": "S", "url": "https://s.example/"}, get=get)
    assert [d["id"] for d in r["datos"]] == ["nomina", "dieta", "comisiones"]
    r["contenido"][0]["nota"] = "Hay que revisarla"
    assert "Hay que revisarla" in fc.informe_md([r], "2026-11-08 12:00 UTC")


ROTO = "UNI\u00c3\u0093N POR LA PATRIA"      # UNIÓN leída como latin-1, como salió en Legislativo
SITIO_DATOS = {"id": "d", "nombre": "D", "url": "https://d.example/", "codificacion": ["api/bloques"]}


def _revisar(cuerpo, status=200):
    return fc.revisar_sitio(SITIO_DATOS, get=fake_get({
        "https://d.example/": (200, "text/html", b"<html>"),
        "https://d.example/api/bloques": (status, "application/json", cuerpo)}))


def test_texto_mal_codificado_es_alarma_tecnica():
    for cuerpo in (json.dumps([ROTO]).encode(),                      # escapado \u00c3
                   json.dumps([ROTO], ensure_ascii=False).encode(),  # en UTF-8
                   '["C\u00c3\u00adVICA"]'.encode(), '["sesi\u00f3n"]'.encode("latin-1")):
        r = _revisar(cuerpo)
        assert [f["dato"] for f in r["tecnicas"]] == ["Codificación de api/bloques"], cuerpo
        assert "mal codificado" in r["tecnicas"][0]["nota"]


def test_tildes_y_portugues_bien_escritos_no_alarman():
    bien = ["UNIÓN CÍVICA RADICAL", "São Paulo", "AÇÃO", "IRMÃOS", "Núñez — «25 °C»", "Â"]
    assert _revisar(json.dumps(bien, ensure_ascii=False).encode())["tecnicas"] == []


def test_una_direccion_de_datos_que_falla_tambien_avisa():
    r = _revisar(b"", status=500)
    assert r["tecnicas"][0]["nota"] == "no se pudo revisar (HTTP 500)"


def test_todos_los_sitios_tienen_datos_para_revisar():
    with open(fc.SITIOS, encoding="utf-8") as f:
        assert all(s.get("codificacion") for s in json.load(f)["sitios"])


def test_espera_conocida_no_alarma_hasta_que_cambia_el_periodo_o_vence():
    sitio = dict(SITIO_DATOS, esperas=[{"dato": "Dieta", "periodo": "recibo A", "hasta": "2027-03-31", "motivo": "m"}])

    def revisar(periodo, hoy):
        ficha = {"formato": "frescura/1", "datos": [{"dato": "Dieta", "periodo": periodo, "estado": "atrasado_contenido"}]}
        return fc.revisar_sitio(sitio, hoy=hoy, get=fake_get({
            "https://d.example/api/frescura": (200, "application/json", json.dumps(ficha).encode()),
            "https://d.example/api/bloques": (200, "application/json", b"[]")}))

    r = revisar("recibo A", "2027-03-31")
    assert r["contenido"] == [] and len(r["conocidas"]) == 1
    assert "Esperas conocidas" in fc.informe_md([r], "hoy")
    assert len(revisar("recibo B", "2027-01-01")["contenido"]) == 1
    assert len(revisar("recibo A", "2027-04-01")["contenido"]) == 1
