"""
pruebas_flujo.py - Recorre los 14 casos como lo haría la interfaz:
cargar -> responder preguntas -> panel del motor -> ejecutar -> figuras -> comparar.
Usa las mismas funciones que app.py, sin abrir la ventana de Gradio.
Uso:  python pruebas_flujo.py      (debe terminar con "Todas las pruebas pasaron")
"""
import os
import matplotlib.pyplot as plt
from app import preguntas_habilitadas, texto_respuestas, sesion_vacia, cargar_contenido, aplicar_respuestas, actualizar, cargar_heuristica_texto, ejecutar_plan
from comparacion import dibujar, comparar

CARPETA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ejemplos_json")
fallas = 0

# Lo que contestaría el usuario en cada caso, y lo que se espera ver.
CASOS = [
    ("01_grafo_sin_costos.json", {"meta": "pocos_pasos", "inicio": "A", "objetivo": "H"}, ["BFS", "DFS"], "BFS"),
    ("02_arbol_sin_costos.json", {"meta": "explorar", "inicio": "A", "objetivo": "G"}, ["BFS", "DFS"], None),
    ("03_grafo_ponderado.json", {"meta": "costo_minimo", "inicio": "A", "objetivo": "H", "cargar_heuristica": False},
     ["UCS", "BFS", "DFS"], "UCS"),
    ("04_grafo_dirigido_ciclo.json", {"meta": "pocos_pasos", "inicio": "A", "objetivo": "E"}, ["BFS", "DFS"], None),
    ("05_laberinto_con_salida.json", {"meta": "pocos_pasos", "inicio": "0,0", "objetivo": "4,5"}, ["BFS", "DFS"], "BFS"),
    ("06_laberinto_sin_salida.json", {"meta": "pocos_pasos", "inicio": "0,0", "objetivo": "0,4"}, ["BFS", "DFS"], "ninguno"),
    ("07_grafo_heuristica.json", {"meta": "costo_minimo", "inicio": "A", "objetivo": "H"}, ["A*", "UCS", "Greedy"], "A*"),
    ("08_grafo_direccion_ambigua.json", {"dirigido": True, "meta": "pocos_pasos", "inicio": "A", "objetivo": "F"},
     ["BFS", "DFS"], None),
    ("09_optimizacion_ag.json", {"sentido": "max"}, ["Algoritmo genético"], "Algoritmo genético"),
    ("15_grafo_clase_greedy_astar.json", {"meta": "heuristicas", "inicio": "S", "objetivo": "H"}, ["Greedy", "A*"], "A*"),
    ("15_grafo_clase_greedy_astar.json", {"meta": "costo_minimo", "inicio": "S", "objetivo": "H"},
     ["A*", "UCS", "Greedy"], "A*"),
    ("14_grafo_hill_climbing.json", {"meta": "optimizar", "sentido": "max", "inicio": "A", "objetivo": "H"},
     ["HC con laterales y reinicios", "HC simple"], "HC con laterales y reinicios"),
]
INVALIDOS = ["10_invalido_json_mal_formado.json", "11_invalido_vecino_inexistente.json",
             "12_invalido_costo_negativo.json", "13_invalido_laberinto_irregular.json"]


def revisar(condicion, mensaje):
    global fallas
    print(("OK    " if condicion else "FALLA ") + mensaje)
    fallas += not condicion


def abrir(nombre):
    with open(os.path.join(CARPETA, nombre), "rb") as f:
        return actualizar(cargar_contenido(sesion_vacia(), f.read(), nombre))


def responder_todo(ses, respuestas):
    """Contesta pregunta por pregunta, como el usuario en la pantalla (sugeridos si no se indica)."""
    for _ in range(10):
        if not ses["preguntas"]:
            break
        nuevas = {}
        for p in ses["preguntas"]:
            nuevas[p["campo"]] = respuestas.get(p["campo"], p["valor_sugerido"])
        ses = aplicar_respuestas(ses, nuevas)
    return ses


for nombre, respuestas, esperados, favorecido in CASOS:
    ses = responder_todo(abrir(nombre), respuestas)
    plan = ses["plan"]
    revisar(plan is not None and plan["listo"] and plan["experimento"]["ejecutar"] == esperados,
            f"{nombre}: el motor elige {', '.join(esperados)}")
    if not (plan and plan["listo"]):
        print("      ", plan and plan["pedir_datos"])
        continue
    resultados = ejecutar_plan(plan)
    figuras = [dibujar(r, plan["entrada"]) for r in resultados]
    comp = comparar(resultados, plan["experimento"])
    plt.close("all")
    ok = len(figuras) == len(resultados) and all(r["pasos"] for r in resultados)
    if favorecido:
        linea = next(l for l in comp["conclusion"].splitlines() if l.startswith("Algoritmo favorecido"))
        ok = ok and favorecido in linea  # en un empate aparece junto con el otro algoritmo
    revisar(ok, f"{nombre}: ejecuta, dibuja, traza y concluye" + (f" (favorecido: {favorecido})" if favorecido else ""))

for nombre in INVALIDOS:
    ses = abrir(nombre)
    revisar(ses["analisis"]["estado"] == "invalido" and ses["analisis"]["errores"] and ses["plan"] is None
            and ses["preguntas"] == [] and not preguntas_habilitadas(ses) and "bloqueadas" in texto_respuestas(ses),
            f"{nombre}: inválido, bloquea las preguntas, explica qué corregir y no ejecuta")

# Pregunta R4: cargar una heurística aparte
ses = responder_todo(abrir("03_grafo_ponderado.json"), {"meta": "costo_minimo", "inicio": "A", "objetivo": "H",
                                                         "cargar_heuristica": True})
ses, errores = cargar_heuristica_texto(ses, '{"objetivo_heuristica": "H", "heuristica": {"A": 6,}}')
revisar(bool(errores) and ses["plan"]["experimento"]["recomendado"] == "UCS",
        "h(n) mal escrita: se avisa y se conserva el análisis anterior")
ses, errores = cargar_heuristica_texto(ses, '{"objetivo_heuristica": "H", "heuristica": '
                                             '{"A": 6, "B": 7, "C": 3, "D": 8, "E": 2, "F": 1, "G": 4, "H": 0}}')
revisar(not errores and ses["plan"]["experimento"]["ejecutar"] == ["A*", "UCS", "Greedy"],
        "h(n) correcta: el motor pasa a A* vs UCS y Greedy")

# Heurística para otro destino: se descartan Greedy y A*
ses = responder_todo(abrir("07_grafo_heuristica.json"), {"meta": "costo_minimo", "inicio": "A", "objetivo": "G",
                                                          "cargar_heuristica": False})
descartados = [d["algoritmo"] for d in ses["plan"]["descartados"]]
revisar("A*" in descartados and "Greedy" in descartados, "h(n) hacia H pero objetivo G: descarta Greedy y A*")

print("\nTodas las pruebas pasaron" if fallas == 0 else f"\n{fallas} prueba(s) fallaron")
