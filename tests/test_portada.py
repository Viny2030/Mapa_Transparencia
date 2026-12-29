"""Portadas: enlaces al inglés propio de cada sitio y monto de MEACI bien rotulado."""
import re
from pathlib import Path

RAIZ = Path(__file__).parent.parent
EN = (RAIZ / "landing_en.html").read_text(encoding="utf-8")
ES = (RAIZ / "main.py").read_text(encoding="utf-8")


def test_el_ingles_no_pasa_por_el_traductor_de_google():
    assert "translate.goog" not in EN
    assert "machine translation" not in EN


def test_cada_sitio_enlaza_a_su_version_en_ingles():
    enlaces = re.findall(r'class="mw-en" href="([^"]+)"', EN)
    propios = [u for u in enlaces if "estrategica" not in u]
    assert len(propios) >= 12
    assert all(u.endswith("/?lang=en") for u in propios)
    for sitio in ("jefatura", "comprar", "contratos", "legislativo", "senadores", "integridad",
                  "justicia", "monitor", "ajuste", "meaci", "decla"):
        assert f"https://{sitio}.ecosistematransparencia.com.ar/?lang=en" in propios, sitio


def test_el_monto_anunciado_no_figura_como_dolares_de_2024():
    # USD 24,7 mil millones es la suma nominal de lo anunciado; en USD de 2024 la OCDE da 33,7
    assert "USD sanctions (2024)" not in EN
    assert "Sanciones totales 2024" not in ES
