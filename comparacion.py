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
    pos, ancho, alto = _posiciones(G)

    turno = {}
    for i, nodo in enumerate(resultado.get("orden") or []):
        turno.setdefault(nodo, i + 1)
    inicio, objetivo = entrada.get("inicio"), entrada.get("objetivo")
    colores, bordes = [], []
    for n in G.nodes:
        colores.append(COLOR_EXPANDIDO if n in turno else "white")
        bordes.append(COLOR_INICIO if n == inicio else COLOR_OBJETIVO if n == objetivo else "black")
    h = entrada.get("heuristica") or {}
    ruta = resultado.get("ruta") or []
    aristas_ruta = list(zip(ruta[:-1], ruta[1:]))

    fig, ax = plt.subplots(figsize=(ancho, alto))
    # Tamaño del nodo según el espacio libre entre nodos, para que nunca se encimen
    diametro = _diametro_nodo(pos, ancho, alto)          # en puntos tipográficos
    tam_nodo = diametro ** 2
    letra = max(7, min(12, diametro * 0.42))
    # node_size igual al de los nodos para que las puntas de flecha no queden escondidas debajo
    flechas = ({"arrows": True, "arrowsize": max(10, letra * 1.3), "node_size": tam_nodo,
                "arrowstyle": "-|>"} if dirigido else {"arrows": False})
    nx.draw_networkx_edges(G, pos, ax=ax, edge_color="#9e9e9e", width=1.1, **flechas)
    if aristas_ruta:
        nx.draw_networkx_edges(G, pos, ax=ax, edgelist=aristas_ruta, edge_color=COLOR_RUTA, width=3.2, **flechas)
    nx.draw_networkx_nodes(G, pos, ax=ax, node_size=tam_nodo, node_color=colores, edgecolors=bordes,
                           linewidths=[3 if b != "black" else 1.4 for b in bordes])
    nx.draw_networkx_labels(G, pos, ax=ax, labels={n: _txt(n) for n in G.nodes}, font_size=letra,
                            font_weight="bold")
    if any(c != 1 for vs in grafo.values() for c in vs.values()):
        nx.draw_networkx_edge_labels(G, pos, ax=ax, font_size=max(7, letra - 2.5), label_pos=0.5,
                                     edge_labels={(a, b): d["peso"] for a, b, d in G.edges(data=True)},
                                     bbox={"boxstyle": "round,pad=0.15", "fc": "white", "ec": "none", "alpha": 0.9})
    # h(n) arriba del nodo (como en los cuadernos de clase) y turno de expansión #n abajo, fuera del círculo
    radio = diametro / 2
    for n, (x, y) in pos.items():
        if n in h:
            ax.annotate(f"h={h[n]}", (x, y), xytext=(0, radio + 2), textcoords="offset points", ha="center",
                        va="bottom", fontsize=max(6.5, letra - 3), color="#1d4ed8",
                        bbox={"boxstyle": "round,pad=0.1", "fc": "white", "ec": "none", "alpha": 0.85})
        if n in turno:
            ax.annotate(f"#{turno[n]}", (x, y), xytext=(0, -radio - 2), textcoords="offset points", ha="center",
                        va="top", fontsize=max(6.5, letra - 3), color="#374151",
                        bbox={"boxstyle": "round,pad=0.1", "fc": "white", "ec": "none", "alpha": 0.85})
    ax.set_title(_titulo(resultado, ancho=int(ancho * 11)), fontsize=11)
    ax.axis("off")
    _margen_para_nodos(ax, pos, ancho, alto, radio, extra_arriba=14 if h else 4, extra_abajo=14 if turno else 4)
    fig.tight_layout(rect=(0, 0.04, 1, 1))   # deja una franja abajo para la leyenda, fuera del grafo
    fig.text(0.01, 0.012, "Borde verde = inicio · borde rojo = objetivo · relleno = expandido · "
             "#n = turno de expansión · rojo = ruta" + (" · h = heurística" if h else ""),
             fontsize=8, color="dimgray")
    return fig


def _por_niveles(G):
    """
    Niveles para un acomodo jerárquico (como se dibujan los árboles en clase):
      - grafo dirigido sin ciclos: generaciones topológicas (S arriba/izquierda, objetivo al final);
      - árbol no dirigido: niveles por anchura desde la raíz (primer nodo del archivo).
    Devuelve None si el grafo no es de ese tipo.
    """
    if G.is_directed():
        if not nx.is_directed_acyclic_graph(G):
            return None
        return [list(nivel) for nivel in nx.topological_generations(G)]
    if len(G) > 1 and nx.is_tree(G):
        raiz = next(iter(G.nodes))
        return [list(nivel) for nivel in nx.bfs_layers(G, raiz)]
    return None


def _ordenar_niveles(G, niveles):
    """Dentro de cada nivel se respeta el orden en que vienen los nodos en el archivo (S, A, B, C...)."""
    orden = {n: i for i, n in enumerate(G.nodes)}
    return [sorted(nivel, key=orden.get) for nivel in niveles]


def _posiciones(G):
    """
    Acomodo estable y legible de los nodos. Devuelve (pos, ancho_figura, alto_figura).
      - Dirigido sin ciclos o árbol -> por niveles (jerárquico), de izquierda a derecha si hay más
        niveles que nodos por nivel, si no de arriba hacia abajo.
      - Cualquier otro grafo -> kamada_kawai (spring_layout con semilla si falta scipy), girado
        para que quede horizontal, con la figura más grande cuantos más nodos haya.
    """
    niveles = _por_niveles(G)
    if niveles:
        niveles = _ordenar_niveles(G, niveles)
        profundo, ancho_max = len(niveles), max(len(nv) for nv in niveles)
        horizontal = profundo > ancho_max
        pos = {}
        for k, nivel in enumerate(niveles):
            for i, n in enumerate(nivel):
                desplazado = i - (len(nivel) - 1) / 2          # centra cada nivel
                pos[n] = (k, -desplazado) if horizontal else (desplazado, -k)
        columnas, filas = (profundo, ancho_max) if horizontal else (ancho_max, profundo)
        ancho = min(13, max(5.5, 1.35 * columnas + 1))
        alto = min(9, max(3.6, 1.2 * filas + 1.2))
        return pos, ancho, alto
    pos = _mejor_acomodo(G)
    pos = _girar_horizontal(pos)
    # El primer nodo del archivo (normalmente el inicio) queda a la izquierda
    primero = next(iter(G.nodes))
    if pos[primero][0] > sum(p[0] for p in pos.values()) / len(pos):
        pos = {n: (-x, y) for n, (x, y) in pos.items()}
    xs, ys = [p[0] for p in pos.values()], [p[1] for p in pos.values()]
    rx, ry = (max(xs) - min(xs)) or 1, (max(ys) - min(ys)) or 1
    area = 1.6 * len(G) + 12                                   # pulgadas² aprox. según número de nodos
    proporcion = min(2.2, max(1.2, rx / ry))
    ancho = min(13, max(5.5, math.sqrt(area * proporcion)))
    alto = min(8.5, max(3.6, ancho / proporcion))
    return pos, ancho, alto


def _mejor_acomodo(G):
    """
    Prueba varios acomodos con resorte (kamada_kawai, que necesita scipy; si no, spring_layout con
    semilla fija) y se queda con el que tenga MENOS aristas cruzadas y, en empate, nodos más separados.
    Siempre da el mismo dibujo para el mismo archivo.
    """
    if len(G) <= 2:
        return nx.spring_layout(G, seed=1)
    candidatos = []
    iniciales = [None, nx.spring_layout(G, seed=1)]
    if nx.check_planarity(G)[0]:
        iniciales.append(nx.planar_layout(G))      # un dibujo plano evita que el resorte se "tuerza"
    for inicial in iniciales:
        try:
            candidatos.append(nx.kamada_kawai_layout(G, pos=inicial))
        except ImportError:                          # sin scipy
            candidatos.append(nx.spring_layout(G, seed=1, pos=inicial, iterations=300,
                                               k=1.5 / math.sqrt(len(G))))
    return min(candidatos, key=lambda p: (_cruces(G, p), -_separacion_minima(p)))


def _cruces(G, pos):
    """Número de pares de aristas que se cruzan en el dibujo (sin contar las que comparten un nodo)."""
    aristas = [(a, b) for a, b in G.edges if a != b]
    if len(aristas) > 400:
        return 0
    def lado(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    total = 0
    for i, (a, b) in enumerate(aristas):
        for c, d in aristas[i + 1:]:
            if len({a, b, c, d}) < 4:
                continue
            p1, p2, p3, p4 = pos[a], pos[b], pos[c], pos[d]
            if lado(p1, p2, p3) * lado(p1, p2, p4) < 0 and lado(p3, p4, p1) * lado(p3, p4, p2) < 0:
                total += 1
    return total


def _separacion_minima(pos):
    """Menor distancia entre dos nodos, relativa al tamaño total del dibujo."""
    puntos = list(pos.values())
    xs, ys = [p[0] for p in puntos], [p[1] for p in puntos]
    tam = max(max(xs) - min(xs), max(ys) - min(ys)) or 1
    return min(math.dist(a, b) for i, a in enumerate(puntos) for b in puntos[i + 1:]) / tam


def _girar_horizontal(pos):
    """Gira el dibujo para que su eje más largo quede horizontal (aprovecha mejor la pantalla)."""
    if len(pos) < 3:
        return pos
    xs, ys = [p[0] for p in pos.values()], [p[1] for p in pos.values()]
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    sxx = sum((x - mx) ** 2 for x in xs)
    syy = sum((y - my) ** 2 for y in ys)
    sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    angulo = 0.5 * math.atan2(2 * sxy, sxx - syy)
    c, s = math.cos(-angulo), math.sin(-angulo)
    return {n: ((x - mx) * c - (y - my) * s, (x - mx) * s + (y - my) * c) for n, (x, y) in pos.items()}


def _margen_para_nodos(ax, pos, ancho, alto, radio, extra_arriba, extra_abajo):
    """Deja espacio alrededor para que ningún círculo ni su h(n) / #n quede cortado por el borde."""
    xs, ys = [p[0] for p in pos.values()], [p[1] for p in pos.values()]
    rx, ry = (max(xs) - min(xs)) or 1, (max(ys) - min(ys)) or 1
    ex, ey = (ancho * 0.84 * 72) / rx, (alto * 0.78 * 72) / ry
    ax.set_xlim(min(xs) - (radio + 8) / ex, max(xs) + (radio + 8) / ex)
    ax.set_ylim(min(ys) - (radio + extra_abajo + 4) / ey, max(ys) + (radio + extra_arriba + 4) / ey)


def _diametro_nodo(pos, ancho, alto):
    """Diámetro del nodo (puntos) = 55 % de la menor distancia entre dos nodos en la figura, entre 22 y 44."""
    xs, ys = [p[0] for p in pos.values()], [p[1] for p in pos.values()]
    rx, ry = (max(xs) - min(xs)) or 1, (max(ys) - min(ys)) or 1
    ex, ey = (ancho * 0.84 * 72) / rx, (alto * 0.78 * 72) / ry  # puntos por unidad del acomodo
    puntos = [(x * ex, y * ey) for x, y in pos.values()]
    minima = min((math.dist(a, b) for i, a in enumerate(puntos) for b in puntos[i + 1:]), default=60)
    return max(22, min(44, 0.55 * minima))


def _dibujar_laberinto(resultado, entrada):
    matriz = entrada["laberinto"]
    filas, columnas = len(matriz), len(matriz[0])
    # Celda de ~0.6 pulgadas (más chica si el laberinto es grande) para que quepa en la pantalla
    lado = max(0.35, min(0.9, 7.5 / max(filas, columnas)))
    fig, ax = plt.subplots(figsize=(max(4, columnas * lado + 1.2), max(3.5, filas * lado + 1.4)))
    vista = [[0.0 if matriz[f][c] == 1 else 1.0 for c in range(columnas)] for f in range(filas)]
    ax.imshow(vista, cmap=matplotlib.colors.ListedColormap(["#1f2937", "white"]), vmin=0, vmax=1)
    # Rejilla fina para distinguir cada celda (fila, columna)
    ax.set_xticks([c - 0.5 for c in range(1, columnas)], minor=True)
    ax.set_yticks([f - 0.5 for f in range(1, filas)], minor=True)
    ax.grid(which="minor", color="#d1d5db", linewidth=0.8)
    ax.tick_params(which="minor", length=0)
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
            ax.add_patch(plt.Rectangle((celda[1] - 0.45, celda[0] - 0.45), 0.9, 0.9, fill=False,
                                       edgecolor=color, linewidth=2.5))
            ax.text(celda[1], celda[0], letra, ha="center", va="center", fontsize=13, fontweight="bold", color=color,
                    zorder=5, bbox={"boxstyle": "circle,pad=0.15", "fc": "white", "ec": color, "lw": 1.5})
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
        filas, columnas = len(problema["laberinto"]), len(problema["laberinto"][0])
        fig.axes[0].set_title(f"Laberinto cargado ({filas} x {columnas}) · oscuro = pared (1) · blanco = libre (0)", fontsize=10)
        return fig
    if not problema.get("grafo"):
        return None
    entrada["grafo"] = problema["grafo"]
    fig = _dibujar_grafo(vacio, entrada)
    h = analisis["hechos"]
    tipo = "Árbol" if h.get("es_arbol") else "Grafo"
    sentido = {True: "dirigido", False: "no dirigido"}.get(h.get("dirigido"), "dirección por confirmar")
    fig.axes[0].set_title(f"{tipo} cargado ({sentido}, {h.get('num_nodos')} nodos)", fontsize=11)
    con_costos = h.get("tiene_costos")
    for texto in fig.texts:
        texto.set_text(("Número en arista = costo" if con_costos else "Sin costos en el archivo: cada conexión vale 1")
                       + (" · h = heurística" if entrada["heuristica"] else "")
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
