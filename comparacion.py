"""
comparacion.py  -  Módulo 5 (figuras por algoritmo) y Módulo 6 (comparación). Parte de Valeria.

    dibujar(resultado, entrada)             -> figura del grafo o laberinto con la ruta (o "Sin camino")
    grafica_convergencia(resultado)         -> evolución del valor (Hill Climbing / genético)
    tabla_resumen(resultado)                -> DataFrame de una fila con las métricas del algoritmo
    comparar(resultados, experimento)       -> {"tabla", "figuras", "conclusion", "advertencias"}

entrada = plan["entrada"] de inferir(); resultado = salida de cualquier algoritmo.
Estilo de figuras como la sección 8 de BFS_vs_DFS_comparativo_RSSO.ipynb:
ruta en rojo y turno de expansión en cada nodo.
"""

import math
import textwrap

import matplotlib
matplotlib.use("Agg")  # sin ventana (funciona en Colab, en Gradio y en servidores)
import matplotlib.pyplot as plt
import networkx as nx
import pandas as pd

COLOR_INICIO = "#2e7d32"
COLOR_OBJETIVO = "#c62828"
COLOR_EXPANDIDO = "#c8e6c9"
COLOR_RUTA = "red"


def _txt(nodo):
    return f"({nodo[0]}, {nodo[1]})" if isinstance(nodo, tuple) else str(nodo)


# ----------------------------------------------------------------------------
# Figura por algoritmo
# ----------------------------------------------------------------------------
def dibujar(resultado, entrada):
    """Dibuja el problema con inicio, objetivo, orden de búsqueda y ruta resaltada."""
    if resultado["algoritmo"] == "Algoritmo genético":
        return grafica_convergencia(resultado)
    if entrada.get("laberinto") is not None:
        return _dibujar_laberinto(resultado, entrada)
    return _dibujar_grafo(resultado, entrada)


def _titulo(resultado, ancho=70):
    if resultado["exito"] and resultado["ruta"]:
        ruta = " → ".join(_txt(n) for n in resultado["ruta"])
        extra = (f" | costo {resultado['costo_total']}" if resultado.get("costo_total") is not None
                 else f" | valor {resultado.get('mejor_valor')}")
        texto = f"Ruta: {ruta}{extra}"
    elif resultado.get("ruta"):
        texto = f"No llegó al objetivo: {' → '.join(_txt(n) for n in resultado['ruta'])}"
    else:
        texto = "Sin camino"
    return resultado["algoritmo"] + "\n" + textwrap.fill(texto, ancho)


def _dibujar_grafo(resultado, entrada):
    grafo = entrada["grafo"]
    dirigido = any(grafo.get(v, {}).get(n) != c for n, vs in grafo.items() for v, c in vs.items())
    G = nx.DiGraph() if dirigido else nx.Graph()
    G.add_nodes_from(grafo)
    for nodo, vecinos in grafo.items():
        for vecino, costo in vecinos.items():
            G.add_edge(nodo, vecino, peso=costo)
    pos = _posiciones(G)

    turno = {}
    for i, nodo in enumerate(resultado.get("orden") or []):
        turno.setdefault(nodo, i + 1)
    inicio, objetivo = entrada.get("inicio"), entrada.get("objetivo")
    colores, bordes = [], []
    for n in G.nodes:
        colores.append(COLOR_EXPANDIDO if n in turno else "white")
        bordes.append(COLOR_INICIO if n == inicio else COLOR_OBJETIVO if n == objetivo else "black")
    h = entrada.get("heuristica") or {}
    def _etiqueta(n):
        # Como en los cuadernos de clase: h(n) en cada nodo cuando hay heurística
        partes = [_txt(n)] + ([f"h={h[n]}"] if n in h else []) + ([f"#{turno[n]}"] if n in turno else [])
        return "\n".join(partes)
    etiquetas = {n: _etiqueta(n) for n in G.nodes}
    ruta = resultado.get("ruta") or []
    aristas_ruta = list(zip(ruta[:-1], ruta[1:]))

    fig, ax = plt.subplots(figsize=(6.6, 4.8))
    # node_size igual al de los nodos para que las puntas de flecha no queden escondidas debajo
    flechas = ({"arrows": True, "arrowsize": 18, "node_size": 2300} if dirigido else {"arrows": False})
    nx.draw_networkx_edges(G, pos, ax=ax, edge_color="gray", width=1.2, **flechas)
    nx.draw_networkx_nodes(G, pos, ax=ax, node_size=2300, node_color=colores, edgecolors=bordes, linewidths=2.5)
    nx.draw_networkx_labels(G, pos, ax=ax, labels=etiquetas, font_size=11)
    if aristas_ruta:
        nx.draw_networkx_edges(G, pos, ax=ax, edgelist=aristas_ruta, edge_color=COLOR_RUTA, width=4, **flechas)
    if any(c != 1 for vs in grafo.values() for c in vs.values()):
        nx.draw_networkx_edge_labels(G, pos, ax=ax, font_size=10,
                                     edge_labels={(a, b): d["peso"] for a, b, d in G.edges(data=True)})
    ax.set_title(_titulo(resultado), fontsize=11)
    ax.axis("off")
    fig.tight_layout(rect=(0, 0.05, 1, 1))   # deja una franja abajo para la leyenda, fuera del grafo
    fig.text(0.01, 0.015, "Borde verde = inicio · borde rojo = objetivo · relleno = expandido · "
             "#n = turno de expansión · rojo = ruta", fontsize=8, color="dimgray")
    return fig


def _posiciones(G):
    """Acomodo estable de los nodos (kamada_kawai necesita scipy; si no está, spring_layout)."""
    try:
        return nx.kamada_kawai_layout(G) if len(G) > 2 else nx.spring_layout(G, seed=1)
    except ImportError:
        return nx.spring_layout(G, seed=1)


def _dibujar_laberinto(resultado, entrada):
    matriz = entrada["laberinto"]
    filas, columnas = len(matriz), len(matriz[0])
    fig, ax = plt.subplots(figsize=(max(4, columnas * 0.9), max(3.5, filas * 0.9)))
    vista = [[0.0 if matriz[f][c] == 1 else 1.0 for c in range(columnas)] for f in range(filas)]
    ax.imshow(vista, cmap="gray", vmin=0, vmax=1)
    turno = {}
    for i, celda in enumerate(resultado.get("orden") or []):
        turno.setdefault(celda, i + 1)
    for (f, c), t in turno.items():
        ax.add_patch(plt.Rectangle((c - 0.5, f - 0.5), 1, 1, color=COLOR_EXPANDIDO))
        ax.text(c + 0.3, f - 0.25, str(t), fontsize=7, color="dimgray", ha="right")
    ruta = resultado.get("ruta") or []
    if len(ruta) > 1:
        ax.plot([c for _, c in ruta], [f for f, _ in ruta], color=COLOR_RUTA, linewidth=3)
    for celda, letra, color in ((entrada.get("inicio"), "S", COLOR_INICIO), (entrada.get("objetivo"), "G", COLOR_OBJETIVO)):
        if celda is not None:
            ax.text(celda[1], celda[0], letra, ha="center", va="center", fontsize=14, fontweight="bold", color=color)
    ax.set_xticks(range(columnas))
    ax.set_yticks(range(filas))
    ax.set_xlabel("columna")
    ax.set_ylabel("fila")
    ax.set_title(_titulo(resultado, ancho=max(30, columnas * 9)), fontsize=9)
    fig.tight_layout()
    return fig


def dibujar_problema(analisis, inicio=None, objetivo=None):
    """
    Vista del problema RECIÉN CARGADO, antes de las preguntas: grafo/árbol con costos (y h(n) si hay),
    laberinto como cuadrícula o los valores del problema de optimización. Resalta inicio y objetivo
    si el usuario ya los eligió. Devuelve None si no hay nada que dibujar (archivo inválido).
    """
    if analisis is None or analisis.get("estado") == "invalido":
        return None
    problema = analisis.get("problema") or {}
    vacio = {"algoritmo": "", "orden": [], "ruta": None, "exito": False}
    if problema.get("optimizacion"):
        datos = problema["optimizacion"]
        d, valores = datos["dominio"], datos["valores_objetivo"]
        xs = [d["min"] + i * d["paso"] for i in range(len(valores))]
        fig, ax = plt.subplots(figsize=(6.6, 3.6))
        ax.bar(xs, valores, color="#c7d2fe", edgecolor="#4f46e5", width=d["paso"] * 0.8)
        for x, v in zip(xs, valores):
            ax.text(x, v, str(v), ha="center", va="bottom", fontsize=8)
        ax.set_xlabel("x (solución candidata)")
        ax.set_ylabel("f(x)")
        ax.set_title(f"Problema de optimización: {datos.get('problema', '')} ({len(valores)} soluciones)", fontsize=11)
        fig.tight_layout()
        return fig
    entrada = {"inicio": inicio, "objetivo": objetivo, "heuristica": problema.get("heuristica")}
    if problema.get("laberinto") is not None:
        entrada["laberinto"] = problema["laberinto"]
        fig = _dibujar_laberinto(vacio, entrada)
        fig.axes[0].set_title("Laberinto cargado (negro = pared 1, blanco = libre 0)", fontsize=10)
        return fig
    if not problema.get("grafo"):
        return None
    entrada["grafo"] = problema["grafo"]
    fig = _dibujar_grafo(vacio, entrada)
    h = analisis["hechos"]
    tipo = "Árbol" if h.get("es_arbol") else "Grafo"
    sentido = {True: "dirigido", False: "no dirigido"}.get(h.get("dirigido"), "dirección por confirmar")
    fig.axes[0].set_title(f"{tipo} cargado ({sentido}, {h.get('num_nodos')} nodos)", fontsize=11)
    for texto in fig.texts:
        texto.set_text("Número en arista = costo" + (" · h = heurística" if entrada["heuristica"] else "")
                       + " · borde verde = inicio · borde rojo = objetivo")
    return fig


def grafica_convergencia(resultado):
    """Valor por iteración (Hill Climbing) o mejor fitness por generación (genético)."""
    fig, ax = plt.subplots(figsize=(7, 3.8))
    historial = resultado.get("historial_valor") or []
    eje = "Generación" if resultado["algoritmo"] == "Algoritmo genético" else "Movimiento"
    if historial:
        ax.plot(range(len(historial)), historial, marker="o")
    else:
        ax.text(0.5, 0.5, "Sin movimientos registrados", ha="center", va="center", transform=ax.transAxes)
    ax.set_xlabel(eje)
    ax.set_ylabel("Valor")
    ax.set_title(f"Convergencia: {resultado['algoritmo']} (mejor valor {resultado.get('mejor_valor')})", fontsize=10)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    return fig


# ----------------------------------------------------------------------------
# Métricas
# ----------------------------------------------------------------------------
def tabla_resumen(resultado):
    """Resumen de ejecución de un algoritmo (manual §8.3, punto 5)."""
    fila = {"Algoritmo": resultado["algoritmo"],
            "Éxito": "Sí" if resultado["exito"] else "No",
            "Ruta / mejor solución": (" → ".join(_txt(n) for n in resultado["ruta"]) if resultado.get("ruta")
                                      else (str(resultado.get("mejor_estado")) if resultado.get("mejor_estado") is not None
                                            else "Sin camino")),
            "Longitud (aristas)": resultado.get("longitud"),
            "Costo total": resultado.get("costo_total"),
            "Nodos expandidos": resultado.get("nodos_expandidos"),
            "Nodos descubiertos": resultado.get("nodos_descubiertos"),
            "Frontera máxima": resultado.get("frontera_max"),
            "Mejor valor": resultado.get("mejor_valor"),
            "Evaluaciones": resultado.get("evaluaciones"),
            "Iteraciones / generaciones": resultado.get("iteraciones"),
            "Reinicios": resultado.get("reinicios_usados"),
            "Tiempo (ms)": resultado.get("tiempo_ms"),
            "Memoria máxima (KB)": resultado.get("memoria_kb"),
            "Terminación": resultado.get("terminacion")}
    return pd.DataFrame([{k: v for k, v in fila.items() if v is not None}])


def comparar(resultados, experimento):
    """
    Módulo 6. Compara solo ejecuciones con las mismas condiciones y genera la
    conclusión automática: criterio -> resultados -> favorecido -> justificación -> limitaciones.
    """
    advertencias = []
    if not resultados:
        return {"tabla": pd.DataFrame(), "figuras": [], "conclusion": "No hay resultados para comparar.",
                "advertencias": ["No se ejecutó ningún algoritmo."]}

    # Condiciones coherentes (manual §9.4)
    claves = [(r["config"].get("inicio"), r["config"].get("objetivo")) for r in resultados]
    if len(set(claves)) > 1:
        advertencias.append("Los algoritmos no usaron el mismo inicio y objetivo; la comparación no es válida.")

    tabla = pd.concat([tabla_resumen(r) for r in resultados], ignore_index=True).set_index("Algoritmo")
    criterio = experimento.get("criterio", "costo_total")
    es_optimizacion = criterio == "mejor_valor"
    figuras = [_barras(resultados, es_optimizacion)]
    if es_optimizacion:
        figuras.append(_convergencias(resultados))

    if any(r["tiempo_ms"] < 1 for r in resultados):
        advertencias.append("Hay tiempos menores a 1 ms: en problemas tan pequeños las diferencias de tiempo "
                            "no son concluyentes.")
    conclusion = (_conclusion_optimizacion(resultados, experimento) if es_optimizacion
                  else _conclusion_rutas(resultados, experimento, criterio))
    return {"tabla": tabla, "figuras": figuras, "conclusion": conclusion, "advertencias": advertencias}


NOMBRE_CRITERIO = {"costo_total": "menor costo total", "longitud": "menor número de pasos",
                   "nodos_expandidos": "menos nodos expandidos", "mejor_valor": "mejor valor alcanzado"}


def _conclusion_rutas(resultados, experimento, criterio):
    exitosos = [r for r in resultados if r["exito"]]
    medidos = "; ".join(
        f"{r['algoritmo']}: " + (f"{r['longitud']} pasos, costo {r['costo_total']}, " if r["exito"] else "sin camino, ")
        + f"{r['nodos_expandidos']} expandidos, {r['tiempo_ms']} ms" for r in resultados)
    lineas = [f"Criterio prioritario: {NOMBRE_CRITERIO.get(criterio, criterio)}.",
              f"Resultados medidos: {medidos}."]
    if not exitosos:
        lineas += ["Algoritmo favorecido: ninguno. No existe camino entre el inicio y el objetivo; todos los "
                   "algoritmos vaciaron su frontera, lo cual es el resultado correcto.",
                   "Limitaciones: solo se probó una instancia."]
        return "\n".join(lineas)
    mejor_valor = min(r[criterio] for r in exitosos)
    ganadores = [r["algoritmo"] for r in exitosos if r[criterio] == mejor_valor]
    if len(ganadores) > 1:
        # Desempate informativo por nodos expandidos
        menos = min(r["nodos_expandidos"] for r in exitosos if r["algoritmo"] in ganadores)
        eficientes = [r["algoritmo"] for r in exitosos if r["algoritmo"] in ganadores and r["nodos_expandidos"] == menos]
        lineas.append(f"Algoritmo favorecido: empate en {NOMBRE_CRITERIO.get(criterio, criterio)} entre "
                      f"{', '.join(ganadores)} ({mejor_valor}). Con menos expansiones: {', '.join(eficientes)} ({menos}).")
    else:
        lineas.append(f"Algoritmo favorecido: {ganadores[0]} ({mejor_valor}).")
    recomendado = experimento.get("recomendado")
    confirma = recomendado in ganadores
    lineas.append("Justificación: " + experimento.get("justificacion", "") + " "
                  + (f"La hipótesis se confirma: {recomendado} obtuvo el mejor resultado en el criterio."
                     if confirma else f"La hipótesis NO se confirma: {recomendado} no fue el mejor en este criterio."))
    lineas.append(_garantias(exitosos, experimento))
    limites = ["solo se probó una instancia y un par inicio-objetivo",
               ("DFS y los empates dependen del orden de los vecinos en el archivo"
                if any(r["algoritmo"] == "DFS" for r in resultados)
                else "los empates dependen del orden de los vecinos en el archivo")]
    if criterio == "longitud":
        limites.append("menos pasos no significa menor costo si las aristas tienen pesos distintos")
    if any(r["algoritmo"] in ("A*", "Greedy") for r in resultados):
        limites.append("el desempeño de Greedy y A* depende de la calidad de h(n)")
    lineas.append("Limitaciones: " + "; ".join(limites) + ".")
    return "\n".join(lineas)


def _garantias(exitosos, experimento):
    """
    Distingue encontrar una ruta válida de demostrar que es óptima (manual §9.3).
    Solo se afirma optimalidad cuando el algoritmo la garantiza con estos datos.
    """
    optimas, validas = [], []
    for r in exitosos:
        nombre = r["algoritmo"]
        if nombre == "UCS":
            optimas.append("UCS (expande por menor g(n) y los costos son >= 0)")
        elif nombre == "A*" and experimento.get("h_admisible"):
            optimas.append("A* (h(n) admisible: nunca sobreestima)")
        elif nombre == "BFS" and experimento.get("costos_iguales"):
            optimas.append("BFS (todos los costos son iguales, así que menos aristas = menor costo)")
        elif nombre == "BFS":
            validas.append("BFS (garantiza la ruta con menos aristas, no la de menor costo)")
        elif nombre == "A*":
            validas.append("A* (h(n) sobreestima en algún nodo, no hay garantía)")
        else:
            validas.append(f"{nombre} (no garantiza el menor costo)")
    partes = []
    if optimas:
        partes.append("costo óptimo garantizado por " + "; ".join(optimas))
    if validas:
        partes.append("solo ruta válida, sin prueba de optimalidad, en " + "; ".join(validas))
    return "Garantía: " + (". También, ".join(partes) if partes else "ninguna ruta encontrada") + "."


def _conclusion_optimizacion(resultados, experimento):
    sentido = resultados[0]["config"].get("sentido", "max")
    def medida(r):
        if r["algoritmo"] == "Algoritmo genético":
            return (f"{r['algoritmo']}: mejor valor {r.get('mejor_valor')} en x = {r.get('mejor_estado')}, "
                    f"{r.get('evaluaciones')} evaluaciones, {r.get('iteraciones')} generaciones")
        return (f"{r['algoritmo']}: valor {r.get('mejor_valor')}, {'llegó' if r['exito'] else 'no llegó'} "
                f"al objetivo, {r.get('evaluaciones')} evaluaciones, {r.get('reinicios_usados', 0)} reinicios")
    medidos = "; ".join(medida(r) for r in resultados)
    genetico = any(r["algoritmo"] == "Algoritmo genético" for r in resultados)
    lineas = [("Criterio prioritario: el mejor valor de la función objetivo " if genetico else
               "Criterio prioritario: llegar al objetivo y, después, el mejor valor ")
              + f"({'mayor' if sentido == 'max' else 'menor'} es mejor).",
              f"Resultados medidos: {medidos}."]

    def clave(r):
        valor = r.get("mejor_valor")
        if valor is None:
            valor = -math.inf if sentido == "max" else math.inf
        return (r["exito"], valor if sentido == "max" else -valor)
    mejor = max(clave(r) for r in resultados)
    ganadores = [r for r in resultados if clave(r) == mejor]
    if len(ganadores) > 1:
        lineas.append("Algoritmo favorecido: empate entre " + ", ".join(r["algoritmo"] for r in ganadores)
                      + ". Con menos evaluaciones: " + min(ganadores, key=lambda r: r["evaluaciones"])["algoritmo"] + ".")
    else:
        lineas.append(f"Algoritmo favorecido: {ganadores[0]['algoritmo']}.")
    lineas.append("Justificación: " + experimento.get("justificacion", ""))
    if any(r["algoritmo"] == "Algoritmo genético" for r in resultados):
        lineas.append("Limitaciones: el resultado depende de la semilla aleatoria, del tamaño de la población y "
                      "del número de generaciones; el genético no garantiza el óptimo global.")
    else:
        lineas.append("Limitaciones: el resultado depende de la semilla aleatoria y del punto de inicio; "
                      "Hill Climbing no garantiza el óptimo global aunque use reinicios; el peso de la arista "
                      "f(A,B) es una evaluación local del estado, no un costo acumulado g(n).")
    return "\n".join(lineas)


def _barras(resultados, es_optimizacion):
    nombres = [r["algoritmo"] for r in resultados]
    if es_optimizacion:
        metricas = [("Evaluaciones", [r.get("evaluaciones") or 0 for r in resultados]),
                    ("Mejor valor", [r.get("mejor_valor") or 0 for r in resultados])]
    else:
        metricas = [("Nodos expandidos", [r["nodos_expandidos"] for r in resultados]),
                    ("Costo total", [r["costo_total"] if r["costo_total"] is not None else 0 for r in resultados])]
    fig, ejes = plt.subplots(1, 2, figsize=(10, 3.8))
    for ax, (titulo, valores) in zip(ejes, metricas):
        barras = ax.bar(nombres, valores, color=["#1565c0", "#90a4ae", "#b0bec5", "#cfd8dc"][:len(nombres)])
        ax.bar_label(barras)
        ax.set_title(titulo)
        ax.tick_params(axis="x", labelsize=8)
    if not es_optimizacion and any(r["costo_total"] is None for r in resultados):
        ejes[1].set_xlabel("0 = sin camino")
    fig.tight_layout()
    return fig


def _convergencias(resultados):
    fig, ax = plt.subplots(figsize=(7, 3.8))
    for r in resultados:
        if r.get("historial_valor"):
            ax.plot(range(len(r["historial_valor"])), r["historial_valor"], marker="o", label=r["algoritmo"])
    ax.set_xlabel("Movimiento / generación")
    ax.set_ylabel("Valor")
    ax.set_title("Convergencia")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    return fig
