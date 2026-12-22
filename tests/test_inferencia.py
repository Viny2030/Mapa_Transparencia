"""Coherencia de inferencia.json y de los enlaces a la página /inferencia."""
import json
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))

import armar_inferencia as ai  # noqa: E402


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
                if g.get("tipo") == "barras" or (f["crudo"] and f["ic"] is None):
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


def test_cada_estimacion_muestra_el_dato_crudo_y_con_quien_se_compara():
    for a in _datos()["analisis"]:
        assert a["experimento"] and a["dato"]
        if a["veredicto"] == "cuenta_exacta":
            continue
        assert a["comparables"] and a["pruebas"], a["id"]
        for g in a["graficos"]:
            assert any(f["crudo"] for f in g["filas"]) and any(not f["crudo"] for f in g["filas"]), a["id"]


def test_probabilidad_de_un_efecto_importante():
    # justo en el umbral: la mitad con el punto de partida plano
    r = ai.probabilidad(5, 2, 5)
    assert r["sube"][1] == 50 and r["sube"][0] < 50 and r["baja"] == [0, 0]
    # sin información, el escéptico manda y el resultado es simétrico
    r = ai.probabilidad(0, 1000, 5)
    assert r["sube"] == r["baja"]
    for a in _datos()["analisis"]:
        for i in a.get("importante", []):
            assert all(0 <= x <= 100 for k in ("sube", "baja") for x in i[k])
            assert i["sube"][1] + i["baja"][1] <= 101


def test_no_se_calcula_probabilidad_donde_fallo_el_control():
    d = {a["id"]: a for a in _datos()["analisis"]}
    assert d["gasto"]["importante"] == [] and d["gasto"]["sin_importante"]
    assert not any("articipación" in i["nombre"]["es"] and "ntrada" in i["nombre"]["es"] for i in d["puerta"]["importante"])


def test_papeles():
    # z confunde, m está en el medio, w solo afecta al resultado, c es posterior
    flechas = [["z", "x"], ["z", "y"], ["x", "m"], ["m", "y"], ["w", "y"], ["q", "x"], ["y", "c"]]
    rol = lambda n, visto=True, z=("z",): ai.papel(n, visto, flechas, "x", "y", z)  # noqa: E731
    assert [rol(n) for n in "xyzmwqc"] == ["causa", "resultado", "controlado", "paso", "solo_resultado", "solo_causa", "posterior"]
    assert rol("z", visto=False) == "no_observado"
    # h llega a la causa solo a través de z, que se controla
    assert ai.papel("h", True, flechas + [["h", "z"], ["h", "y"]], "x", "y", ("z",)) == "bloqueado"
    with pytest.raises(ValueError):
        rol("z", z=())


def test_el_grafo_de_compras_es_el_corregido():
    g = next(a for a in _datos()["analisis"] if a["id"] == "compras")["grafo"]
    faltaban = [["periodo", "modalidad"], ["periodo", "historial"], ["historial", "modalidad"], ["modalidad", "monto"]]
    assert all(x in g["aristas"] for x in faltaban)
    assert {n["id"]: n["papel"] for n in g["nodos"]}["historial"] == "bloqueado"


def test_predicciones_del_grafo():
    nodo = lambda n, o=True: {"id": n, "observado": o}  # noqa: E731
    flecha = lambda a, d: {"origen": a, "destino": d}  # noqa: E731
    cadena = {"nodos": [nodo("a"), nodo("b"), nodo("c")], "aristas": [flecha("a", "b"), flecha("b", "c")]}
    assert ai.predicciones(cadena) == [("a", "c")]
    cadena["aristas"].append(flecha("a", "c"))
    assert ai.predicciones(cadena) == []


def test_el_iri_no_se_describe_como_probabilidad():
    texto = (RAIZ / "whitepaper_iri.md").read_text(encoding="utf-8")
    assert "measure the probability" not in texto and "interpretable as a percentile" not in texto


def _analisis(ident):
    return next(a for a in _datos()["analisis"] if a["id"] == ident)


def test_compras_dice_que_la_cantidad_de_ganadores_si_baja():
    r = _analisis("compras")["respuesta"]
    assert "0,13" in r["es"] and "0,24" in r["es"] and "no lo confirma" in r["es"]
    assert "0.13" in r["en"] and "0.24" in r["en"] and "does not confirm" in r["en"]


def test_las_flechas_que_los_datos_pidieron_estan_dibujadas():
    faltaban = {"compras": [["adjudicado", "recurrencia"]],
                "puerta": [["organismo", "via"], ["periodo", "via"], ["sector", "via"]],
                "mandato": [["calendario", "bloque"], ["ultimo_anio", "bloque"]]}
    for ident, flechas in faltaban.items():
        assert all(f in _analisis(ident)["grafo"]["aristas"] for f in flechas), ident
    papel = lambda i, n: {x["id"]: x["papel"] for x in _analisis(i)["grafo"]["nodos"]}[n]  # noqa: E731
    assert papel("compras", "adjudicado") == "paso"
    assert papel("mandato", "bloque") == "paso" and papel("mandato", "calendario") == "controlado"
