"""Señales de compras (/compras): cálculo, datos publicados y rutas."""
import importlib.util
import json
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def _script():
    spec = importlib.util.spec_from_file_location("comprar_actualizar", RAIZ / "scripts" / "comprar_actualizar.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _textos():
    conv = "Número Procedimiento;Monto Estimado\n"
    adj = ("Número Procedimiento;Nro SAF;Descripcion SAF;Tipo de Procedimiento;Ejercicio;CUIT;Monto;"
           "Moneda;Tipo;Tipo de Operación\n")
    for i in range(40):
        conv += f"P{i};10000\n"  # 100,00 con dos decimales implícitos
        monto = 130 if i < 10 else 100
        proveedor = "A" if i < 20 else f"B{i}"
        adj += f"P{i};1;Org;Licitacion Pública;2025;{proveedor};{monto};Peso Argentino;Original;Proceso de Compra\n"
    # no cuentan: contratación directa, ampliación y un ejercicio fuera de la ventana
    for tipo, ejercicio, clase in (("Contratación Directa", "2025", "Original"),
                                   ("Licitacion Pública", "2025", "Ampliación"),
                                   ("Licitacion Pública", "2019", "Original")):
        adj += f"X{tipo}{ejercicio}{clase};1;Org;{tipo};{ejercicio};A;100;Peso Argentino;{clase};Proceso de Compra\n"
    return {"convocatorias": conv, "adjudicaciones": adj}


def test_senales_por_organismo():
    d = _script().procesar(_textos())
    assert d["ejercicios"] == ["2023", "2024", "2025"]
    assert d["organismos"] == [{"organismo": "Org", "procesos": 41, "pct_directas": 2.4,
                                "competitivos": 40, "pct_proveedor_principal": 50.0,
                                "comparables": 40, "pct_sobre_estimado": 25.0}]
    assert d["medianas"] == {"pct_directas": 2.4, "pct_proveedor_principal": 50.0, "pct_sobre_estimado": 25.0}
    assert d["cobertura"]["con_las_tres"] == 1


def test_lo_publicado_no_identifica_empresas():
    texto = (RAIZ / "comprar.json").read_text(encoding="utf-8")
    assert not re.search(r"(?<!\d)(20|23|24|27|30|33|34)-?\d{8}-?\d(?!\d)", texto)
    assert "CUIT" not in texto


def test_pagina_y_rutas():
    principal = (RAIZ / "main.py").read_text(encoding="utf-8")
    for ruta in ('"/compras"', '"/comprar.json"', 'href="/compras"'):
        assert ruta in principal
    assert 'href="/compras?lang=en"' in (RAIZ / "landing_en.html").read_text(encoding="utf-8")
    html = (RAIZ / "compras.html").read_text(encoding="utf-8")
    assert "fetch('/comprar.json')" in html and "presentar-una-denuncia" in html
    assert json.loads((RAIZ / "comprar.json").read_text(encoding="utf-8"))["organismos"]
