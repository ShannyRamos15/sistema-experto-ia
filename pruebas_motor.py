"""
pruebas_motor.py - Verifica preguntas_pendientes() e inferir() con los casos de ejemplos_json/.
Uso:  python pruebas_motor.py      (debe terminar con "Todas las pruebas pasaron")
"""
import os
from analisis import analizar_json, cargar_archivo
from motor import preguntas_pendientes, inferir

CARPETA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ejemplos_json")
fallas = 0


def cargar(nombre):
    return analizar_json(cargar_archivo(os.path.join(CARPETA, nombre)))


def revisar(condicion, mensaje):
    global fallas
    print(("OK    " if condicion else "FALLA ") + mensaje)
    fallas += not condicion


def ids(preguntas):
    return [p["id"] for p in preguntas]


def reglas(plan):
    return [r["id"] for r in plan["reglas_activadas"]]


# ---------------- Preguntas dinámicas ----------------
a = cargar("01_grafo_sin_costos.json")
p = preguntas_pendientes(a, {})
revisar(ids(p) == ["P2"] and p[0]["opciones"] == ["pocos_pasos", "costo_minimo", "explorar"],
        "Grafo sin costos: pregunta la meta; ofrece 'menor costo' (UCS con costo 1) pero no 'optimizar'")
p = preguntas_pendientes(a, {"meta": "pocos_pasos"})
revisar(ids(p) == ["R1", "R1b"], "Ruta: pide inicio y objetivo, no maximizar/minimizar ni h(n)")
revisar(preguntas_pendientes(a, {"meta": "pocos_pasos", "inicio": "A", "objetivo": "H"}) == [],
        "Con todo respondido ya no hay preguntas")

a = cargar("08_grafo_direccion_ambigua.json")
revisar(ids(preguntas_pendientes(a, {})) == ["P3"], "Dirección ambigua: primero pregunta P3, sola")

a = cargar("03_grafo_ponderado.json")
revisar(preguntas_pendientes(a, {})[0]["opciones"] == ["pocos_pasos", "costo_minimo", "explorar", "optimizar"],
        "Grafo ponderado: ofrece menor costo y optimizar")
p = preguntas_pendientes(a, {"meta": "costo_minimo", "inicio": "A", "objetivo": "H"})
revisar(ids(p) == ["R4"], "Menor costo sin heurística: pregunta si quiere cargar h(n)")
p = preguntas_pendientes(a, {"meta": "optimizar"})
revisar(ids(p) == ["H1", "R1", "R1b", "H3", "H4", "H5", "H6"], "Hill Climbing: max/min, inicio, objetivo, laterales, reinicios...")

a = cargar("05_laberinto_con_salida.json")
p = preguntas_pendientes(a, {"meta": "costo_minimo"})
revisar(ids(p) == ["R1", "R1b", "R2", "R3"] and p[0]["etiquetas"][0] == "(0, 0)",
        "Laberinto: inicio, objetivo, movimientos y costo, con etiquetas (fila, columna)")

a = cargar("09_optimizacion_ag.json")
revisar(ids(preguntas_pendientes(a, {})) == ["G1", "G2", "G3", "G4", "G5"],
        "Optimización 4.5: no pregunta la meta; pide sentido y parámetros del genético")
revisar(preguntas_pendientes(cargar("10_invalido_json_mal_formado.json"), {}) == [],
        "Archivo inválido: no hay preguntas")

# ---------------- Motor de inferencia ----------------
plan = inferir(cargar("01_grafo_sin_costos.json"), {"meta": "pocos_pasos", "inicio": "A", "objetivo": "H"})
revisar(plan["listo"] and plan["experimento"]["regla"] == "E1" and plan["experimento"]["ejecutar"] == ["BFS", "DFS"],
        "Pocos pasos -> E1: BFS vs DFS")
revisar({d["algoritmo"] for d in plan["descartados"]} == {"Greedy", "A*", "Hill Climbing", "Algoritmo genético"},
        "Descarta Greedy y A* (sin h), HC (sin pesos) y genético")
revisar(plan["entrada"]["grafo"]["A"] == {"B": 1, "C": 1}, "La entrada trae el grafo normalizado")
plan = inferir(cargar("01_grafo_sin_costos.json"), {"meta": "costo_minimo", "inicio": "A", "objetivo": "H",
                                                    "cargar_heuristica": False})
revisar(plan["listo"] and plan["experimento"]["regla"] == "E1" and plan["experimento"]["ejecutar"] == ["BFS", "UCS", "DFS"]
        and any("costo 1" in x for x in plan["avisos"]),
        "Sin costos + menor costo -> E1 con UCS (costo 1 avisado) como contraste")
revisar("memoria_kb" in plan["experimento"]["metricas"], "Las métricas del experimento incluyen la memoria")

plan = inferir(cargar("03_grafo_ponderado.json"), {"meta": "costo_minimo", "inicio": "A", "objetivo": "H", "cargar_heuristica": False})
revisar(plan["experimento"]["regla"] == "E2" and plan["experimento"]["ejecutar"] == ["UCS", "BFS", "DFS"],
        "Menor costo sin h(n) -> E2: UCS vs BFS y DFS")

a = cargar("07_grafo_heuristica.json")
plan = inferir(a, {"meta": "costo_minimo", "inicio": "A", "objetivo": "H"})
revisar(plan["experimento"]["regla"] == "E3" and plan["experimento"]["ejecutar"] == ["A*", "UCS", "Greedy"]
        and "garantiza el óptimo" in plan["experimento"]["hipotesis"],
        "Menor costo con h(n) admisible -> E3: A* vs UCS y Greedy")
plan = inferir(a, {"meta": "costo_minimo", "inicio": "A", "objetivo": "G", "cargar_heuristica": False})
revisar("V5" in reglas(plan) and plan["experimento"]["regla"] == "E2",
        "Objetivo distinto al de la h(n) -> V5, descarta Greedy/A* y cae en E2")
plan = inferir(a, {"meta": "heuristicas", "inicio": "A", "objetivo": "H"})
revisar(plan["experimento"]["regla"] == "E4" and plan["experimento"]["ejecutar"] == ["Greedy", "A*"],
        "Evaluar heurísticas -> E4: Greedy vs A*")
plan = inferir(a, {"meta": "heuristicas", "inicio": "A", "objetivo": "G"})
revisar(not plan["listo"] and plan["pedir_datos"], "Evaluar heurísticas sin h(n) para G -> pide datos")

a = cargar("05_laberinto_con_salida.json")
plan = inferir(a, {"meta": "costo_minimo", "inicio": "0,0", "objetivo": "(4, 5)", "movimientos": 4, "costo_movimiento": 1})
revisar(plan["listo"] and plan["experimento"]["regla"] == "E3" and plan["entrada"]["heuristica"][(0, 0)] == 9,
        "Laberinto con 4 movimientos -> Manhattan y E3 (acepta '0,0' y '(4, 5)')")
plan = inferir(a, {"meta": "costo_minimo", "inicio": (0, 0), "objetivo": (4, 5), "movimientos": 8, "costo_movimiento": 1})
revisar(plan["experimento"]["regla"] == "E1" and "Greedy" not in plan["compatibles"]
        and plan["experimento"]["ejecutar"] == ["BFS", "UCS", "DFS"]
        and (1, 1) in plan["entrada"]["grafo"][(0, 0)],
        "Laberinto con 8 movimientos -> sin Manhattan; costos iguales -> E1")
plan = inferir(a, {"meta": "pocos_pasos", "inicio": (0, 2), "objetivo": (4, 5)})
revisar(not plan["listo"] and "V4" in reglas(plan) and "pared" in plan["pedir_datos"][0], "Inicio en una pared -> V4")
plan = inferir(a, {"meta": "pocos_pasos", "inicio": (9, 9), "objetivo": (4, 5)})
revisar(not plan["listo"] and "fuera" in plan["pedir_datos"][0], "Inicio fuera del laberinto -> V4")

a = cargar("03_grafo_ponderado.json")
plan = inferir(a, {"meta": "optimizar", "sentido": "max", "inicio": "A", "objetivo": "H",
                   "laterales": 3, "reinicios": 50, "iter_max": 100, "semilla": 7})
revisar(plan["experimento"]["regla"] == "E6" and plan["experimento"]["ejecutar"] == ["HC con laterales y reinicios", "HC simple"]
        and plan["entrada"]["laterales"] == 3, "Optimizar en grafo ponderado -> E6: HC con laterales y reinicios vs HC simple")
for arbol in ("16_arbol_ponderado_hill_climbing.json", "17_arbol_dirigido_hill_climbing.json"):
    plan = inferir(cargar(arbol), {"meta": "optimizar", "sentido": "max", "inicio": "A", "objetivo": "G",
                                   "laterales": 3, "reinicios": 50, "iter_max": 100, "semilla": 7})
    revisar(plan["listo"] and plan["experimento"]["regla"] == "E6", f"Árbol ponderado ({arbol[:2]}) -> E6 Hill Climbing")
plan = inferir(a, {"meta": "optimizar", "sentido": "max", "inicio": "A", "objetivo": "H", "laterales": -1})
revisar(not plan["listo"] and "laterales" in plan["pedir_datos"][0], "Laterales negativos -> pide corregir")
plan = inferir(a, {"meta": "pocos_pasos", "inicio": "A", "objetivo": "A"})
revisar(not plan["listo"] and "mismo" in plan["pedir_datos"][0], "Inicio igual al objetivo -> V4")
plan = inferir(a, {"meta": "pocos_pasos", "inicio": "Z", "objetivo": "A"})
revisar(not plan["listo"] and "no existe" in plan["pedir_datos"][0], "Nodo inexistente -> V4")

plan = inferir(cargar("09_optimizacion_ag.json"), {"sentido": "max"})
revisar(plan["listo"] and plan["experimento"]["regla"] == "E7" and plan["entrada"]["poblacion"] == 20
        and "BFS" not in plan["compatibles"], "Optimización 4.5 -> E7 genético; BFS/DFS descartados")

a = cargar("08_grafo_direccion_ambigua.json")
plan = inferir(a, {"meta": "pocos_pasos", "inicio": "A", "objetivo": "F"})
revisar(not plan["listo"] and reglas(plan) == ["V3"], "Ambiguo sin responder P3 -> V3 y no ejecuta")
plan = inferir(a, {"dirigido": True, "meta": "pocos_pasos", "inicio": "A", "objetivo": "F"})
revisar(plan["listo"] and plan["entrada"]["grafo"]["B"] == {"D": 1}, "Con P3 = dirigido -> ejecuta respetando direcciones")
plan = inferir(cargar("11_invalido_vecino_inexistente.json"), {})
revisar(not plan["listo"] and reglas(plan) == ["V2"], "Archivo inválido -> V2 y no ejecuta")
plan = inferir(cargar("10_invalido_json_mal_formado.json"), {})
revisar(reglas(plan) == ["V1"], "JSON mal formado -> V1")

print("\nEjemplo de panel de explicación (07, menor costo, A -> H):\n")
print(inferir(cargar("07_grafo_heuristica.json"), {"meta": "costo_minimo", "inicio": "A", "objetivo": "H"})["explicacion"])
print("\nTodas las pruebas pasaron" if fallas == 0 else f"\n{fallas} prueba(s) fallaron")
