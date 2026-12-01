"""
pruebas_optimizacion.py - Verifica Hill Climbing, el algoritmo genético y la comparación.
Uso:  python pruebas_optimizacion.py      (debe terminar con "Todas las pruebas pasaron")
"""
import os
import matplotlib.pyplot as plt
from analisis import analizar_json, cargar_archivo
from busquedas import bfs, ucs, a_estrella, greedy
from optimizacion import hill_climbing, algoritmo_genetico
from comparacion import dibujar, grafica_convergencia, tabla_resumen, comparar

CARPETA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ejemplos_json")
fallas = 0


def cargar(nombre):
    return analizar_json(cargar_archivo(os.path.join(CARPETA, nombre)))


def revisar(condicion, mensaje):
    global fallas
    print(("OK    " if condicion else "FALLA ") + mensaje)
    fallas += not condicion


# ---------------- Hill Climbing (archivo 14) ----------------
g = cargar("14_grafo_hill_climbing.json")["problema"]["grafo"]
simple = hill_climbing(g, "A", "H", "max", laterales=0, reinicios=0, nombre="HC simple")
revisar(not simple["exito"] and simple["ruta"] == ["A", "C"], "HC simple se queda en C (C-D vale lo mismo: meseta)")
mejorado = hill_climbing(g, "A", "H", "max", laterales=3, reinicios=50, nombre="HC con laterales")
revisar(mejorado["exito"] and mejorado["ruta"] == list("ACDGH"), "HC con laterales cruza la meseta: A-C-D-G-H")
revisar(mejorado["costo_total"] is None and "mejor_valor" in mejorado,
        "HC no reporta costo acumulado g(n): usa f(A,B) como valor del estado")
columnas = list(mejorado["pasos"][0].keys())
revisar(columnas[:4] == ["Paso", "Intento", "Estado", "Valor del estado"], "Traza HC con Paso, Intento, Estado, Valor...")
revisar(hill_climbing(g, "A", "Z")["exito"] is False, "HC con objetivo inexistente: error claro, no se cae")
otra = hill_climbing(g, "A", "H", "max", laterales=3, reinicios=50, nombre="HC con laterales")
revisar(otra["ruta"] == mejorado["ruta"], "Misma semilla = mismo resultado (se puede repetir el experimento)")

# ---------------- Algoritmo genético (archivo 09) ----------------
opt = cargar("09_optimizacion_ag.json")["problema"]["optimizacion"]
ag = algoritmo_genetico(opt, "max", 20, 30, 0.1, 7)
revisar(ag["mejor_estado"] == 8 and ag["mejor_valor"] == 12, "Genético: encuentra x = 8 con valor 12")
revisar(len(ag["historial_valor"]) == 31 and "Generación" in ag["pasos"][0], "Genético: traza por generación")
revisar(algoritmo_genetico(opt, "min", 20, 30, 0.1, 7)["mejor_valor"] == min(opt["valores_objetivo"]),
        "Genético también minimiza (encuentra el valor más bajo)")

# ---------------- Figuras y comparación ----------------
a = cargar("07_grafo_heuristica.json")
g, h = a["problema"]["grafo"], a["problema"]["heuristica"]
entrada = {"grafo": g, "inicio": "A", "objetivo": "H", "laberinto": None}
resultados = [a_estrella(g, "A", "H", h), ucs(g, "A", "H"), greedy(g, "A", "H", h)]
fig = dibujar(resultados[0], entrada)
revisar("Ruta: A → C → E → H" in fig.axes[0].get_title(), "dibujar(): título con la ruta y el costo")
plt.close("all")
comp = comparar(resultados, {"criterio": "costo_total", "recomendado": "A*", "justificacion": "x"})
revisar(list(comp["tabla"].index) == ["A*", "UCS", "Greedy"], "comparar(): tabla con una fila por algoritmo")
revisar("empate" in comp["conclusion"] and "Con menos expansiones: A*" in comp["conclusion"],
        "Conclusión reconoce el empate A*/UCS y desempata por expansiones")
revisar("se confirma" in comp["conclusion"], "Conclusión dice si la hipótesis se confirma")
revisar(any("1 ms" in adv for adv in comp["advertencias"]), "Advierte que tiempos < 1 ms no son concluyentes")
revisar("Garantía: costo óptimo garantizado por UCS" in comp["conclusion"] and "solo ruta válida" in comp["conclusion"],
        "Conclusión separa ruta óptima garantizada (UCS) de ruta válida (A* sin dato de admisibilidad, Greedy)")
comp = comparar(resultados, {"criterio": "costo_total", "recomendado": "A*", "justificacion": "x", "h_admisible": True})
revisar("A* (h(n) admisible" in comp["conclusion"] and "Greedy (no garantiza" in comp["conclusion"],
        "Con h(n) admisible: A* y UCS garantizan el óptimo; Greedy solo da una ruta válida")
revisar("Memoria máxima (KB)" not in comp["tabla"].columns, "Sin ejecutar_busqueda no se inventa la memoria")

sin = bfs({"A": {"B": 1}, "B": {"A": 1}, "C": {}}, "A", "C")
fig = dibujar(sin, {"grafo": {"A": {"B": 1}, "B": {"A": 1}, "C": {}}, "inicio": "A", "objetivo": "C", "laberinto": None})
revisar("Sin camino" in fig.axes[0].get_title(), "Sin ruta: la figura dice 'Sin camino'")
comp = comparar([sin], {"criterio": "longitud", "recomendado": "BFS", "justificacion": ""})
revisar("ninguno" in comp["conclusion"], "Sin ruta: la conclusión no elige ganador")

comp = comparar([mejorado, simple], {"criterio": "mejor_valor", "justificacion": "x"})
revisar("favorecido: HC con laterales" in comp["conclusion"] and len(comp["figuras"]) == 2,
        "Comparación HC: gana la variante que llega; incluye gráfica de convergencia")
revisar(tabla_resumen(ag).loc[0, "Mejor valor"] == 12, "tabla_resumen() del genético")
plt.close("all")
grafica_convergencia(ag)
plt.close("all")

from analisis import analizar_json as _an, cargar_archivo as _ca
_g = _an(_ca(os.path.join(CARPETA, "16_arbol_ponderado_hill_climbing.json")))["problema"]["grafo"]
_r = hill_climbing(_g, "A", "G", "max", 3, 50, 100, 7, nombre="HC con laterales y reinicios")
revisar(_r["ruta"][0] != "A" and _r["intento_mejor"] > 1 and "tras reinicio desde" in _r["mensaje"],
        "HC: si la mejor ruta viene de un reinicio, se dice el intento y desde dónde partió")
_r = hill_climbing(_g, "A", "G", "max", 0, 0, 100, 7)
revisar(_r["intento_mejor"] == 1 and _r["ruta"][0] == "A", "HC simple: la ruta parte del inicio elegido")
print("\nTodas las pruebas pasaron" if fallas == 0 else f"\n{fallas} prueba(s) fallaron")
