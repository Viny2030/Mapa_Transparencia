"""El JavaScript incrustado en las páginas tiene que compilar (un apóstrofo sin escapar deja la página en blanco)."""
import glob
import os
import re
import shutil
import subprocess

import pytest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGINAS = sorted(os.path.basename(p) for p in glob.glob(os.path.join(RAIZ, "*.html")))


@pytest.mark.skipif(shutil.which("node") is None, reason="requiere node")
@pytest.mark.parametrize("pagina", PAGINAS)
def test_el_javascript_de_la_pagina_compila(pagina, tmp_path):
    with open(os.path.join(RAIZ, pagina), encoding="utf-8") as f:
        html = f.read()
    for i, (atributos, codigo) in enumerate(re.findall(r"<script\b([^>]*)>(.*?)</script>", html, re.S | re.I)):
        if "src=" in atributos or "ld+json" in atributos or not codigo.strip():
            continue
        archivo = tmp_path / f"{i}.{'mjs' if 'module' in atributos else 'js'}"
        archivo.write_text(codigo, encoding="utf-8")
        r = subprocess.run(["node", "--check", str(archivo)], capture_output=True, text=True, encoding="utf-8", errors="replace")
        assert r.returncode == 0, f"{pagina}, script {i}:\n{r.stderr}"
