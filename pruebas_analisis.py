"""
pruebas_analisis.py - Verifica analizar_json() con todos los archivos de ejemplos_json/.
Uso:  python pruebas_analisis.py      (debe terminar con "Todas las pruebas pasaron")
"""
import os
from analisis import analizar_json, cargar_archivo, aplicar_direccion, heuristica_manhattan

CARPETA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ejemplos_json")

# archivo -> (estado esperado, formato esperado, estructura esperada)
ESPERADO = {
    "01_grafo_sin_costos.json":            ("valido",   "grafo_simple",     "grafo"),
    "02_arbol_sin_costos.json":            ("valido",   "grafo_simple",     "arbol"),
    "03_grafo_ponderado.json":             ("valido",   "grafo_ponderado",  "grafo"),
    "04_grafo_dirigido_ciclo.json":        ("valido",   "grafo_simple",     "grafo"),
    "05_laberinto_con_salida.json":        ("valido",   "laberinto",        "laberinto"),
    "06_laberinto_sin_salida.json":        ("valido",   "laberinto",        "laberinto"),
    "07_grafo_heuristica.json":            ("valido",   "grafo_heuristica", "grafo"),
    "08_grafo_direccion_ambigua.json":     ("ambiguo",  "grafo_simple",     "grafo"),
    "09_optimizacion_ag.json":             ("valido",   "optimizacion",     "optimizacion"),
    "10_invalido_json_mal_formado.json":   ("invalido", None,               None),
    "11_invalido_vecino_inexistente.json": ("invalido", "grafo_ponderado",  None),
    "12_invalido_costo_negativo.json":     ("invalido", "grafo_ponderado",  None),
    "13_invalido_laberinto_irregular.json":("invalido", "laberinto",        None),
    "14_grafo_hill_climbing.json":         ("valido",   "grafo_ponderado",  "grafo"),
    "16_arbol_ponderado_hill_climbing.json":  ("valido", "grafo_ponderado",  "arbol"),
    "17_arbol_dirigido_hill_climbing.json":   ("valido", "grafo_ponderado",  "arbol"),
    "18_grafo_manual_pares_heuristica.json":  ("ambiguo", "grafo_heuristica", "grafo"),
}

fallas = 0
for archivo, (estado, formato, estructura) in ESPERADO.items():
    r = analizar_json(cargar_archivo(os.path.join(CARPETA, archivo)))
    ok = (r["estado"], r["formato"], r["hechos"]["estructura"]) == (estado, formato, estructura)
    fallas += not ok
    print(f"{'OK ' if ok else 'FALLA'} {archivo:40} {r['estado']:8} | {r['resumen']}")
    for e in r["errores"]:
        print("      error:", e)
    if not ok:
        print("      esperado:", estado, formato, estructura, "| obtenido:", r["estado"], r["formato"], r["hechos"]["estructura"])

# Pruebas puntuales de hechos
def revisar(condicion, mensaje):
    global fallas
    if not condicion:
        fallas += 1
        print("FALLA", mensaje)

r = analizar_json(cargar_archivo(os.path.join(CARPETA, "01_grafo_sin_costos.json")))
revisar(r["hechos"]["dirigido"] is False and r["problema"]["grafo"]["A"] == {"B": 1, "C": 1}, "grafo simple normalizado con costo 1")
r = analizar_json(cargar_archivo(os.path.join(CARPETA, "02_arbol_sin_costos.json")))
revisar(r["hechos"]["es_arbol"] and r["hechos"]["num_aristas"] == 6, "árbol con 6 aristas")
r = analizar_json(cargar_archivo(os.path.join(CARPETA, "04_grafo_dirigido_ciclo.json")))
revisar(r["hechos"]["dirigido"] is True and not r["hechos"]["es_arbol"] and r["hechos"]["num_aristas"] == 5, "dirigido con ciclo")
r = analizar_json(cargar_archivo(os.path.join(CARPETA, "07_grafo_heuristica.json")))
revisar(r["hechos"]["tiene_heuristica"] and r["hechos"]["heuristica_admisible"] is True and r["hechos"]["objetivo_heuristica"] == "H", "heurística admisible hacia H")
r = analizar_json(cargar_archivo(os.path.join(CARPETA, "08_grafo_direccion_ambigua.json")))
d = aplicar_direccion(r, True)
revisar(d["estado"] == "valido" and d["hechos"]["dirigido"] is True and d["problema"]["grafo"]["B"] == {"D": 1}, "aplicar dirigido")
n = aplicar_direccion(r, False)
revisar(n["hechos"]["dirigido"] is False and "A" in n["problema"]["grafo"]["B"], "aplicar no dirigido agrega regresos")
revisar(r["hechos"]["dirigido"] is None, "aplicar_direccion no modifica el original")
r = analizar_json(cargar_archivo(os.path.join(CARPETA, "05_laberinto_con_salida.json")))
revisar(r["problema"]["grafo"][(0, 0)] == {(0, 1): 1}, "vecinos del laberinto en (0,0)")
revisar(heuristica_manhattan(r["problema"]["laberinto"], (4, 5))[(0, 0)] == 9, "Manhattan (0,0)->(4,5) = 9")
r = analizar_json(cargar_archivo(os.path.join(CARPETA, "11_invalido_vecino_inexistente.json")))
revisar(any("'Z'" in e for e in r["errores"]) and any("cinco" in e for e in r["errores"]), "errores con el dato exacto")
# Casos extra escritos a mano
revisar(analizar_json("")["estado"] == "invalido", "archivo vacío")
revisar(analizar_json("[1, 2]")["estado"] == "invalido", "lista en vez de objeto")
revisar(analizar_json('{"A": ["B"], "B": {"A": 1}}')["estado"] == "invalido", "formatos mezclados")
revisar(analizar_json('{"A": {"B": true}, "B": {"A": 1}}')["estado"] == "invalido", "true no es costo")
h = analizar_json('{"tipo":"grafo","grafo":{"A":{"B":5},"B":{"A":5}},"objetivo_heuristica":"B","heuristica":{"A":9,"B":0}}')
revisar(h["hechos"]["heuristica_admisible"] is False, "detecta heurística que sobreestima")
revisar(analizar_json('{"laberinto": [[1, 1], [1, 1]]}')["estado"] == "invalido", "laberinto sin celdas libres")


# Formato del manual §4.4 escrito como JSON: listas de pares [vecino, costo]
r = analizar_json(cargar_archivo(os.path.join(CARPETA, "18_grafo_manual_pares_heuristica.json")))
revisar(r["problema"]["grafo"]["S"] == {"A": 2, "B": 4} and r["hechos"]["tiene_costos"]
        and r["hechos"]["objetivo_heuristica"] == "H",
        "listas de pares -> grafo ponderado; objetivo de h(n) deducido (único h = 0)")
r = analizar_json('{"A": [["B", 2]], "B": [["A", "dos"]]}')
revisar(r["estado"] == "invalido" and any("dos" in e for e in r["errores"]), "par con costo no numérico -> inválido")
r = analizar_json(cargar_archivo(os.path.join(CARPETA, "17_arbol_dirigido_hill_climbing.json")))
revisar(r["hechos"]["es_arbol"] and r["hechos"]["raiz"] == "A", "árbol dirigido: raíz A")

print("\nTodas las pruebas pasaron" if fallas == 0 else f"\n{fallas} prueba(s) fallaron")
