"""Botones de carga manual en la página /informe."""
import re
from pathlib import Path

HTML = (Path(__file__).resolve().parent.parent / "informe.html").read_text(encoding="utf-8")


def test_la_nomina_de_jefatura_tiene_los_dos_enlaces():
    bloque = re.search(r"const ACCIONES = \{.*?\n\};", HTML, re.S).group(0)
    assert "'jefatura/nomina'" in bloque
    assert "https://mapadelestado.dyte.gob.ar/back/api/datos.php?db=m&id=9&fi=csv" in bloque
    assert "https://github.com/Viny2030/jefatura_gabinete/upload/main/nomina" in bloque


def test_textos_en_dos_idiomas():
    for clave in ("bajar", "subir", "subirayuda"):
        assert len(re.findall(rf"\b{clave}: '[^']+'", HTML.split("const t = k")[0])) == 2


def test_los_datos_de_cada_sitio_se_traducen_en_ingles():
    for campo in ("d.dato", "d.nota", "d.fuente", "d.periodo", "d.frecuencia"):
        assert f"esc(tr({campo})" in HTML
