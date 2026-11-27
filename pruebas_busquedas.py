"""
pruebas_busquedas.py - Verifica BFS, DFS, UCS, Greedy y A* con los casos de ejemplos_json/.
Uso:  python pruebas_busquedas.py      (debe terminar con "Todas las pruebas pasaron")
"""
import os
from analisis import analizar_json, cargar_archivo, construir_grafo_laberinto
from busquedas import bfs, dfs, ucs, greedy, a_estrella

CARPETA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ejemplos_json")
fallas = 0


def cargar(nombre):
    return analizar_json(cargar_archivo(os.path.join(CARPETA, nombre)))


def revisar(condicion, mensaje):
    global fallas
    print(("OK    " if condicion else "FALLA ") + mensaje)
    fallas += not condicion


# Grafo de clase A-H sin costos (mismo resultado que BFS_vs_DFS_comparativo)
g = cargar("01_grafo_sin_costos.json")["problema"]["grafo"]
r = bfs(g, "A", "H")
revisar(r["orden"] == list("ABCDEFGH") and r["ruta"] == list("ABEH"), "BFS: orden por niveles A..H y ruta A-B-E-H")
r = dfs(g, "A", "H")
revisar(r["orden"] == list("ABDGEH"), "DFS: orden A B D G E H (vecinos en el orden del archivo)")
revisar(list(r["pasos"][0].keys())[:4] == ["Paso", "Frontera antes", "Nodo extraído", "Padre"],
        "Traza BFS/DFS con columnas Paso, Frontera antes, Nodo extraído, Padre...")

# Grafo ponderado del profesor
g = cargar("03_grafo_ponderado.json")["problema"]["grafo"]
r = ucs(g, "A", "H")
revisar(r["ruta"] == list("ACEH") and r["costo_total"] == 8, "UCS: A-C-E-H con costo 8")
revisar(bfs(g, "A", "H")["costo_total"] == 10, "BFS en grafo ponderado: menos pasos pero costo 10")

# Heurística admisible
a = cargar("07_grafo_heuristica.json")
g, h = a["problema"]["grafo"], a["problema"]["heuristica"]
r_a, r_u, r_g = a_estrella(g, "A", "H", h), ucs(g, "A", "H"), greedy(g, "A", "H", h)
revisar(r_a["costo_total"] == 8 and r_a["nodos_expandidos"] == 4, "A*: costo 8 con 4 expansiones")
revisar(r_u["costo_total"] == 8 and r_u["nodos_expandidos"] == 7, "UCS: costo 8 con 7 expansiones (A* expande menos)")
revisar(r_g["ruta"] == list("ACFH") and r_g["costo_total"] == 12, "Greedy: A-C-F-H, más rápido pero costo 12")
revisar("g(n)" in r_a["pasos"][0] and "f(n)" in r_a["pasos"][0], "Traza A* con columnas g(n), h(n), f(n)")
revisar(greedy(g, "A", "H")["exito"] is False and "error" in greedy(g, "A", "H")["terminacion"],
        "Greedy sin heurística: error claro, no se cae")

# Laberintos
lab = cargar("05_laberinto_con_salida.json")["problema"]["laberinto"]
g = construir_grafo_laberinto(lab, 4)
revisar(bfs(g, (0, 0), (4, 5))["longitud"] == 9, "Laberinto: BFS llega en 9 pasos")
revisar(dfs(g, (0, 0), (4, 5))["longitud"] == 19, "Laberinto: DFS llega en 19 pasos (no es la más corta)")
lab = cargar("06_laberinto_sin_salida.json")["problema"]["laberinto"]
g = construir_grafo_laberinto(lab, 4)
r = bfs(g, (0, 0), (0, 4))
revisar(not r["exito"] and not r["ruta"] and "sin ruta" in r["terminacion"], "Laberinto sin salida: 'sin ruta', sin error")

# Grafo dirigido con ciclo
g = cargar("04_grafo_dirigido_ciclo.json")["problema"]["grafo"]
r = dfs(g, "A", "E")
revisar(r["exito"] and r["ruta"] == list("ABDE"), "Dirigido con ciclo: DFS no se queda en el ciclo A-B-C-A")

# Datos incorrectos
revisar(bfs({"A": {}}, "A", "Z")["exito"] is False, "Objetivo inexistente: devuelve error, no se cae")

print("\nTodas las pruebas pasaron" if fallas == 0 else f"\n{fallas} prueba(s) fallaron")
