"""Señales de obra pública (/contratar): cálculo, datos publicados y rutas."""
import importlib.util
import json
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def _script():
    spec = importlib.util.spec_from_file_location("contratar_actualizar", RAIZ / "scripts" / "contratar_actualizar.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


TEXTOS = {
    "procedimientos": "proceso_numero;organismo_nombre;proceso_estado\n"
                      "1-LPU21;Org A;Adjudicado\n2-LPU21;Org A;Adjudicado\n",
    "ofertas": "proceso_numero;oferente_cuit;desestimada_si_no\n"
               "1-LPU21;111;Aceptada\n1-LPU21;111;Aceptada\n1-LPU21;222;Eliminada\n"
               "2-LPU21;111;Aceptada\n2-LPU21;222;Descartada\n",
    "contratos": "proceso_numero;contratista_cuit\n1-LPU21;111\n2-LPU21;111\n",
    "actas": "proceso_numero;id_oferta\n1-LPU21;1\n2-LPU21;2\n2-LPU21;3\n",
}


def test_eliminadas_y_repetidas_no_cuentan():
    d = _script().procesar(TEXTOS)
    assert d["un_oferente"] == {"casos": 1, "total": 2, "pct": 50.0}
    assert d["cobertura"]["coinciden_con_actas"] == 2


def test_pocos_procesos_no_muestran_porcentaje():
    assert _script().procesar(TEXTOS)["organismos"][0]["pct_un_oferente"] is None


def test_lo_publicado_no_identifica_empresas():
    texto = (RAIZ / "contratar.json").read_text(encoding="utf-8")
    assert not re.search(r"(?<!\d)(20|23|24|27|30|33|34)-?\d{8}-?\d(?!\d)", texto)
    assert "razon_social" not in texto


def test_pagina_y_rutas():
    principal = (RAIZ / "main.py").read_text(encoding="utf-8")
    for ruta in ('"/contratar"', '"/contratar.json"'):
        assert ruta in principal
    assert 'href="/contratar"' in principal
    assert 'href="/contratar?lang=en"' in (RAIZ / "landing_en.html").read_text(encoding="utf-8")
    assert json.loads((RAIZ / "contratar.json").read_text(encoding="utf-8"))["organismos"]


def test_la_pagina_explica_las_senales_y_como_denunciar():
    html = (RAIZ / "contratar.html").read_text(encoding="utf-8")
    assert "https://doi.org/10.1787/cbe05a56-en" in html
    assert "presentar-una-denuncia-por-conductas-anticompetitivas" in html
    assert html.count("tSenales:") == 2 and html.count("denunciar:") == 2
