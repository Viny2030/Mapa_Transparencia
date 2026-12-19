"""Los manuales en español e inglés tienen la misma estructura y enlaces que funcionan."""
import json
import re
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
MANUALES = {"es": "manual.html", "en": "manual_en.html"}


def _leer(idioma):
    return (RAIZ / MANUALES[idioma]).read_text(encoding="utf-8")


@pytest.mark.parametrize("idioma", MANUALES)
def test_indice_y_numeracion(idioma):
    html = _leer(idioma)
    indice = re.findall(r'<li><a href="#([\w-]+)">', html.split("</nav>")[1])
    secciones = re.findall(r'<section id="([\w-]+)">\s*<h2>(\d+)\. ', html)
    assert indice == [s for s, _ in secciones]
    assert [int(n) for _, n in secciones] == list(range(1, len(secciones) + 1))


def test_mismas_secciones_en_los_dos_idiomas():
    ids = [re.findall(r'\bid="([\w-]+)"', _leer(i)) for i in MANUALES]
    assert ids[0] == ids[1]
    # y la misma cantidad de filas, por si se agrega una en un solo idioma
    assert _leer("es").count("<tr>") == _leer("en").count("<tr>")


@pytest.mark.parametrize("idioma", MANUALES)
def test_inferencia_causal_enlaza_cada_analisis(idioma):
    analisis = json.loads((RAIZ / "inferencia.json").read_text(encoding="utf-8"))["analisis"]
    base = "/inferencia" + ("?lang=en" if idioma == "en" else "")
    for a in analisis:
        assert f'href="{base}#{a["id"]}"' in _leer(idioma), a["id"]
