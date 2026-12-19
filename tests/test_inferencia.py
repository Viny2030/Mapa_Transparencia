"""Coherencia de inferencia.json y de los enlaces a la página /inferencia."""
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def _datos():
    return json.loads((RAIZ / "inferencia.json").read_text(encoding="utf-8"))


def _textos(o):
    """Todos los textos {"es", "en"} del archivo."""
    if isinstance(o, dict):
        if set(o) == {"es", "en"}:
            yield o
        else:
            for v in o.values():
                yield from _textos(v)
    elif isinstance(o, list):
        for v in o:
            yield from _textos(v)


def test_todo_en_dos_idiomas():
    textos = list(_textos(_datos()))
    assert len(textos) > 50
    assert all(x["es"].strip() and x["en"].strip() for x in textos)


def test_analisis_completos():
    d = _datos()["analisis"]
    assert [a["id"] for a in d] == ["compras", "puerta", "ajuste", "gasto", "mandato"]
    for a in d:
        assert a["veredicto"] in {"no_concluyente", "cuenta_exacta"}
        assert all(u.startswith("https://github.com/Viny2030/") for u in a["enlaces"].values())
        # solo la cuenta exacta puede no tener reglas previas ni intervalos
        assert ("preregistro" in a["enlaces"]) == (a["veredicto"] == "no_concluyente")
        for g in a["graficos"]:
            for f in g["filas"]:
                if g.get("tipo") == "barras":
                    assert f["ic"] is None
                else:
                    assert f["ic"][0] <= f["valor"] <= f["ic"][1], f["nombre"]


def test_la_descomposicion_cierra():
    ajuste = next(a for a in _datos()["analisis"] if a["id"] == "ajuste")
    for g in ajuste["graficos"]:
        *partes, total = [f["valor"] for f in g["filas"]]
        assert abs(sum(partes) - total) < 0.01


def test_grafos_sin_ciclos_y_con_causa_y_resultado():
    for a in _datos()["analisis"]:
        g = a["grafo"]
        ids = {n["id"] for n in g["nodos"]}
        assert {x for arista in g["aristas"] for x in arista} == ids, a["id"]
        assert {*g["tratamiento"], g["resultado"]} <= ids
        assert any(not n["observado"] for n in g["nodos"]), a["id"]
        # la página calcula columnas por camino más largo: un ciclo la colgaría
        quedan = set(ids)
        while quedan:
            sin_entrada = {n for n in quedan if not any(b == n and o in quedan for o, b in g["aristas"])}
            assert sin_entrada, f"{a['id']}: ciclo"
            quedan -= sin_entrada


def test_enlazada_desde_las_dos_portadas():
    principal = (RAIZ / "main.py").read_text(encoding="utf-8")
    assert 'href="/inferencia"' in principal and 'href="/inferencia?lang=en"' in principal
    assert '@app.get("/inferencia"' in principal and '@app.get("/inferencia.json")' in principal
    assert 'href="/inferencia?lang=en"' in (RAIZ / "landing_en.html").read_text(encoding="utf-8")
