"""
pruebas_profesor.py - Revisa los 4 archivos con los que el profesor evalúa el sistema
(carpeta pruebas_profesor/): identificación del modelo, preguntas que se hacen, resultados de
cada algoritmo (comparados contra valores calculados a mano / con networkx) y que el dibujo
no encime nodos.
Uso:  python pruebas_profesor.py      (debe terminar con "Todas las pruebas pasaron")
"""
import math
import os

import matplotlib.pyplot as plt
import networkx as nx

from analisis import analizar_json, aplicar_direccion
from motor import preguntas_pendientes
from app import sesion_vacia, cargar_contenido, aplicar_respuestas, actualizar, ejecutar_plan
from comparacion import dibujar, dibujar_problema, _posiciones

CARPETA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pruebas_profesor")
fallas = 0


def revisar(condicion, mensaje):
    global fallas
    print(("OK    " if condicion else "FALLA ") + mensaje)
    fallas += not condicion


def leer(nombre):
    with open(os.path.join(CARPETA, nombre), encoding="utf-8") as f:
        return f.read()


# 1) Identificación del modelo y primera pregunta
ESPERADO = {
    "prueba1.json": ("valido", "grafo_simple", False, 18, "P2"),
    "prueba2.json": ("valido", "grafo_ponderado", False, 18, "P2"),
    "prueba4.json": ("valido", "laberinto", False, 60, "P2"),
    "prueba5.json": ("ambiguo", "grafo_heuristica", None, 24, "P3"),
}
for nombre, (estado, formato, dirigido, nodos, primera) in ESPERADO.items():
    a = analizar_json(leer(nombre))
    p = preguntas_pendientes(a)
    revisar(a["estado"] == estado and a["formato"] == formato and a["hechos"]["dirigido"] == dirigido
            and a["hechos"]["num_nodos"] == nodos and p and p[0]["id"] == primera,
            f"{nombre}: {formato}, {nodos} nodos/celdas, primera pregunta {primera}")
a5 = analizar_json(leer("prueba5.json"))
revisar(preguntas_pendientes(a5)[0]["valor_sugerido"] is True,
        "prueba5.json: ninguna conexión tiene regreso -> se sugiere 'dirigido'")
revisar(a5["hechos"]["objetivo_heuristica"] == "Z" and a5["hechos"]["heuristica_admisible"],
        "prueba5.json: h(n) hacia Z y admisible")
revisar(not analizar_json(leer("prueba1.json"))["hechos"]["tiene_costos"], "prueba1.json: sin costos (costo 1)")
p1 = preguntas_pendientes(analizar_json(leer("prueba1.json")))[0]
revisar("cada conexión vale 1" in p1["etiquetas"][p1["opciones"].index("costo_minimo")] and "no trae costos" in p1["ayuda"],
        "prueba1.json: 'menor costo' aclara que sin costos cada conexión vale 1")
p2 = preguntas_pendientes(analizar_json(leer("prueba2.json")))[0]
revisar(p2["etiquetas"][p2["opciones"].index("costo_minimo")] == "Camino de menor costo" and not p2["ayuda"],
        "prueba2.json: con costos, la opción 'menor costo' no lleva aclaración")


# 2) Resultados de cada algoritmo: (archivo, respuestas, {algoritmo: (costo, pasos)})
def ejecutar(nombre, respuestas):
    ses = actualizar(cargar_contenido(sesion_vacia(), leer(nombre), nombre))
    preguntas_hechas = []
    for _ in range(10):
        if not ses["preguntas"]:
            break
        preguntas_hechas += [p["id"] for p in ses["preguntas"]]
        ses = aplicar_respuestas(ses, {p["campo"]: respuestas.get(p["campo"], p["valor_sugerido"])
                                       for p in ses["preguntas"]})
    return ses, preguntas_hechas


CASOS = [
    ("prueba1.json", {"meta": "pocos_pasos", "inicio": "A", "objetivo": "R"}, ["P2", "R1", "R1b"],
     {"BFS": (9, 9), "DFS": (12, 12)}),
    ("prueba2.json", {"meta": "costo_minimo", "inicio": "A", "objetivo": "R", "cargar_heuristica": False},
     ["P2", "R1", "R1b", "R4"], {"UCS": (52, 13), "BFS": (62, 9), "DFS": (66, 12)}),
    ("prueba4.json", {"meta": "heuristicas", "inicio": "0,0", "objetivo": "9,9"}, ["P2", "R1", "R1b", "R2", "R3"],
     {"Greedy": (28, 28), "A*": (24, 24)}),
    ("prueba5.json", {"dirigido": True, "meta": "costo_minimo", "inicio": "S", "objetivo": "Z"},
     ["P3", "P2", "R1", "R1b"], {"A*": (26, 7), "UCS": (26, 7), "Greedy": (34, 7)}),
]
for nombre, respuestas, preguntas, esperados in CASOS:
    ses, hechas = ejecutar(nombre, respuestas)
    revisar(hechas == preguntas, f"{nombre}: pregunta solo {', '.join(preguntas)} (hizo {', '.join(hechas)})")
    plan = ses["plan"]
    if not (plan and plan["listo"]):
        revisar(False, f"{nombre}: el plan no quedó listo")
        continue
    resultados = {r["algoritmo"]: r for r in ejecutar_plan(plan)}
    for alg, (costo, pasos) in esperados.items():
        r = resultados.get(alg)
        revisar(r is not None and r["exito"] and r["costo_total"] == costo and r["longitud"] == pasos,
                f"{nombre}: {alg} costo {costo}, {pasos} pasos")
    for r in resultados.values():
        dibujar(r, plan["entrada"])
    plt.close("all")

# Óptimos de referencia calculados con networkx (independiente de busquedas.py)
for nombre, ini, fin, optimo in [("prueba2.json", "A", "R", 52), ("prueba5.json", "S", "Z", 26)]:
    a = analizar_json(leer(nombre))
    if a["estado"] == "ambiguo":
        a = aplicar_direccion(a, True)
    g = a["problema"]["grafo"]
    G = (nx.DiGraph if a["hechos"]["dirigido"] else nx.Graph)()
    G.add_weighted_edges_from((x, y, c) for x, vs in g.items() for y, c in vs.items())
    revisar(nx.dijkstra_path_length(G, ini, fin) == optimo, f"{nombre}: networkx confirma costo óptimo {optimo}")


# 3) Dibujo: ningún par de nodos encimado (distancia > diámetro del nodo)
def separacion_ok(nombre, dirigido=None):
    a = analizar_json(leer(nombre))
    if dirigido is not None:
        a = aplicar_direccion(a, dirigido)
    g = a["problema"]["grafo"]
    G = nx.DiGraph() if a["hechos"]["dirigido"] else nx.Graph()
    G.add_nodes_from(g)
    G.add_edges_from((x, y) for x, vs in g.items() for y in vs)
    pos, ancho, alto = _posiciones(G)
    xs, ys = [p[0] for p in pos.values()], [p[1] for p in pos.values()]
    ex = ancho * 0.84 * 72 / ((max(xs) - min(xs)) or 1)
    ey = alto * 0.78 * 72 / ((max(ys) - min(ys)) or 1)
    pts = [(x * ex, y * ey) for x, y in pos.values()]
    minima = min(math.dist(p, q) for i, p in enumerate(pts) for q in pts[i + 1:])
    return minima >= 22 / 0.55 * 0.99   # el diámetro mínimo del nodo es 22 pt = 55 % de la separación


for nombre, d in [("prueba1.json", None), ("prueba2.json", None), ("prueba5.json", True)]:
    revisar(separacion_ok(nombre, d), f"{nombre}: los nodos no se enciman en el dibujo")
for nombre in ESPERADO:
    fig = dibujar_problema(analizar_json(leer(nombre)) if nombre != "prueba5.json"
                           else aplicar_direccion(analizar_json(leer(nombre)), True))
    revisar(fig is not None, f"{nombre}: se dibuja la vista del problema")
    plt.close("all")

print("\nTodas las pruebas pasaron" if fallas == 0 else f"\n{fallas} prueba(s) fallaron")
