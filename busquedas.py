"""
busquedas.py  -  Módulo 5, búsqueda de caminos (parte de Leonardo).

Todos los algoritmos tienen la misma firma y devuelven el mismo diccionario
(contrato de la sección 11 de la planeación):

    bfs(grafo, inicio, objetivo, heuristica=None)        -> resultado
    dfs(grafo, inicio, objetivo, heuristica=None)        -> resultado
    ucs(grafo, inicio, objetivo, heuristica=None)        -> resultado
    greedy(grafo, inicio, objetivo, heuristica)          -> resultado
    a_estrella(grafo, inicio, objetivo, heuristica)      -> resultado

    ejecutar_busqueda(nombre, entrada)  -> llama al algoritmo correcto con plan["entrada"]

grafo = grafo normalizado {nodo: {vecino: costo}} que entrega analizar_json()/inferir().
Funciona igual con grafos y con laberintos (nodos (fila, columna)).

Convenciones de clase:
  - Semana 6: BFS usa una fila FIFO, DFS una pila LIFO, UCS una cola de prioridad por g(n).
    BFS y DFS marcan un nodo como visitado AL ENTRAR a la frontera; UCS lo marca al SALIR.
    En UCS, si hay empate, sale el que entró primero.
  - Semana 7: Greedy usa heapq con (h(n), nodo) y marca visitados AL DESCUBRIR (como el cuaderno).
  - Semana 8: A* usa heapq con (f(n), h(n), nodo): menor f; si empata, menor h. Usa 'procesados'.
  - Los vecinos se revisan en el orden del archivo. DFS los mete a la pila al revés
    para que salgan en ese mismo orden.
"""

import heapq
import time
import tracemalloc
from collections import deque


# ----------------------------------------------------------------------------
# Utilidades comunes
# ----------------------------------------------------------------------------
def _txt(nodo):
    """Texto de un nodo: 'A' o '(0, 1)' en laberintos."""
    return f"({nodo[0]}, {nodo[1]})" if isinstance(nodo, tuple) else str(nodo)


def _lista(nodos):
    return "[" + ", ".join(_txt(n) for n in nodos) + "]"


def _num(valor):
    """Muestra 4 en vez de 4.0."""
    return int(valor) if isinstance(valor, float) and valor.is_integer() else valor


def _validar(grafo, inicio, objetivo, heuristica, necesita_h, nombre):
    """Revisa la entrada. Devuelve un mensaje de error o None."""
    if not isinstance(grafo, dict) or not grafo:
        return f"{nombre}: el grafo está vacío."
    if inicio not in grafo:
        return f"{nombre}: el inicio {_txt(inicio)} no existe en el grafo."
    if objetivo not in grafo:
        return f"{nombre}: el objetivo {_txt(objetivo)} no existe en el grafo."
    if necesita_h:
        if not heuristica:
            return f"{nombre} necesita una heurística h(n) y no se recibió."
        faltan = [n for n in grafo if n not in heuristica]
        if faltan:
            return f"{nombre}: falta h(n) para {_lista(faltan[:5])}."
    return None


def _padre_txt(padre, nodo):
    """Padre del nodo extraído para la columna "Padre" (manual §8.2); el inicio no tiene padre."""
    return _txt(padre[nodo]) if padre.get(nodo) is not None else "—"


def reconstruir_ruta(padre, objetivo):
    """Sigue los padres desde el objetivo hasta el inicio (igual que en clase)."""
    if objetivo not in padre:
        return None
    ruta, nodo = [], objetivo
    while nodo is not None:
        ruta.append(nodo)
        nodo = padre[nodo]
    return ruta[::-1]


def costo_de_ruta(grafo, ruta):
    """Suma de los costos de las aristas de la ruta."""
    if not ruta:
        return None
    return _num(sum(grafo[a][b] for a, b in zip(ruta[:-1], ruta[1:])))


def _resultado(nombre, grafo, inicio, objetivo, padre, orden, pasos, inicio_reloj,
               descubiertos, frontera_max, criterio_frontera, error=None):
    """Arma el diccionario del contrato para cualquier búsqueda."""
    ruta = None if error else reconstruir_ruta(padre, objetivo)
    exito = ruta is not None
    if error:
        terminacion = "error en los datos"
    elif exito:
        terminacion = "objetivo alcanzado"
    else:
        terminacion = "sin ruta (la frontera se vació sin llegar al objetivo)"
    return {
        "algoritmo": nombre,
        "exito": exito,
        "ruta": ruta,
        "costo_total": costo_de_ruta(grafo, ruta) if exito else None,
        "longitud": len(ruta) - 1 if exito else None,
        "orden": orden,
        "tipo_orden": "expandidos",
        "nodos_expandidos": len(orden),
        "nodos_descubiertos": descubiertos,
        "frontera_max": frontera_max,
        "pasos": pasos,
        "terminacion": terminacion,
        "mensaje": error or ("Ruta: " + " → ".join(_txt(n) for n in ruta) if exito else "Sin camino"),
        "tiempo_ms": round((time.perf_counter() - inicio_reloj) * 1000, 3),
        "config": {"inicio": inicio, "objetivo": objetivo, "frontera": criterio_frontera},
    }


def _error(nombre, grafo, inicio, objetivo, mensaje, criterio):
    return _resultado(nombre, grafo or {}, inicio, objetivo, {}, [], [], time.perf_counter(), 0, 0,
                      criterio, error=mensaje)


# ----------------------------------------------------------------------------
# BFS (Semana 6, Clase 1): fila FIFO
# ----------------------------------------------------------------------------
def bfs(grafo, inicio, objetivo, heuristica=None):
    reloj = time.perf_counter()
    error = _validar(grafo, inicio, objetivo, None, False, "BFS")
    if error:
        return _error("BFS", grafo, inicio, objetivo, error, "Fila FIFO")

    fila = deque([inicio])
    visitados = {inicio}
    padre = {inicio: None}
    orden, pasos = [], []
    frontera_max = 1

    while fila:
        antes = list(fila)
        actual = fila.popleft()            # sale el PRIMERO
        orden.append(actual)
        agregados, repetidos = [], []
        if actual != objetivo:
            for vecino in grafo[actual]:
                if vecino not in visitados:
                    visitados.add(vecino)  # visitado al entrar a la fila
                    padre[vecino] = actual
                    fila.append(vecino)    # entra al FINAL
                    agregados.append(vecino)
                else:
                    repetidos.append(vecino)
        frontera_max = max(frontera_max, len(fila))
        pasos.append({
            "Paso": len(pasos) + 1,
            "Frontera antes": _lista(antes),
            "Nodo extraído": _txt(actual),
            "Padre": _txt(padre[actual]) if padre[actual] is not None else "—",
            "Vecinos": _lista(grafo[actual]) if actual != objetivo else "— (objetivo)",
            "Agrega": _lista(agregados),
            "Ya visitados": _lista(repetidos),
            "Frontera después": _lista(fila),
            "Visitados": _lista(sorted(visitados, key=str)),
        })
        if actual == objetivo:
            break

    return _resultado("BFS", grafo, inicio, objetivo, padre, orden, pasos, reloj,
                      len(visitados), frontera_max, "Fila FIFO")


# ----------------------------------------------------------------------------
# DFS (Semana 6, Clase 2): pila LIFO
# ----------------------------------------------------------------------------
def dfs(grafo, inicio, objetivo, heuristica=None):
    reloj = time.perf_counter()
    error = _validar(grafo, inicio, objetivo, None, False, "DFS")
    if error:
        return _error("DFS", grafo, inicio, objetivo, error, "Pila LIFO")

    pila = [inicio]
    visitados = {inicio}
    padre = {inicio: None}
    orden, pasos = [], []
    frontera_max = 1

    while pila:
        antes = list(pila)
        actual = pila.pop()                # sale el ÚLTIMO
        orden.append(actual)
        agregados, repetidos = [], []
        if actual != objetivo:
            # Se agregan al revés para que el primer vecino del archivo quede arriba de la pila
            for vecino in reversed(list(grafo[actual])):
                if vecino not in visitados:
                    visitados.add(vecino)
                    padre[vecino] = actual
                    pila.append(vecino)
                    agregados.append(vecino)
                else:
                    repetidos.append(vecino)
        frontera_max = max(frontera_max, len(pila))
        pasos.append({
            "Paso": len(pasos) + 1,
            "Frontera antes": _lista(antes),
            "Nodo extraído": _txt(actual),
            "Padre": _txt(padre[actual]) if padre[actual] is not None else "—",
            "Vecinos": _lista(grafo[actual]) if actual != objetivo else "— (objetivo)",
            "Agrega": _lista(agregados),
            "Ya visitados": _lista(repetidos),
            "Frontera después": _lista(pila),
            "Visitados": _lista(sorted(visitados, key=str)),
        })
        if actual == objetivo:
            break

    return _resultado("DFS", grafo, inicio, objetivo, padre, orden, pasos, reloj,
                      len(visitados), frontera_max, "Pila LIFO")


# ----------------------------------------------------------------------------
# Búsquedas con cola de prioridad: UCS, Greedy y A*
# ----------------------------------------------------------------------------
def _busqueda_prioridad(nombre, grafo, inicio, objetivo, heuristica, modo):
    """
    modo = "ucs"    -> prioridad g(n)
           "greedy" -> prioridad h(n)
           "astar"  -> prioridad f(n) = g(n) + h(n)
    La frontera es un diccionario {nodo: g(n)} que conserva el orden de llegada,
    así en un empate sale el que entró primero (como en la clase de UCS).
    """
    reloj = time.perf_counter()
    criterio = {"ucs": "Cola de prioridad por g(n)", "greedy": "Cola de prioridad por h(n)",
                "astar": "Cola de prioridad por f(n) = g(n) + h(n)"}[modo]
    error = _validar(grafo, inicio, objetivo, heuristica, modo != "ucs", nombre)
    if error:
        return _error(nombre, grafo, inicio, objetivo, error, criterio)

    h = heuristica or {}

    def prioridad(nodo, g):
        if modo == "ucs":
            return g
        if modo == "greedy":
            return h[nodo]
        return g + h[nodo]

    def mostrar_frontera(frontera):
        partes = []
        for nodo, g in frontera.items():
            if modo == "ucs":
                partes.append(f"{_txt(nodo)}(g={_num(g)})")
            elif modo == "greedy":
                partes.append(f"{_txt(nodo)}(h={_num(h[nodo])})")
            else:
                partes.append(f"{_txt(nodo)}(f={_num(g + h[nodo])})")
        return "[" + ", ".join(partes) + "]"

    frontera = {inicio: 0}
    padre = {inicio: None}
    g_de = {}            # g(n) con el que se expandió cada nodo
    expandidos = set()
    descubiertos = {inicio}
    orden, pasos = [], []
    frontera_max = 1

    while frontera:
        antes = mostrar_frontera(frontera)
        actual = min(frontera, key=lambda n: prioridad(n, frontera[n]))  # empate: el primero que entró
        g_actual = frontera.pop(actual)
        expandidos.add(actual)
        orden.append(actual)
        cambios = []
        if actual != objetivo:
            for vecino, costo in grafo[actual].items():
                nuevo_g = g_actual + costo
                if vecino in expandidos:
                    if modo == "astar" and nuevo_g < g_de[vecino]:
                        # h(n) no consistente: se reabre el nodo porque se encontró un camino más barato
                        expandidos.discard(vecino)
                    else:
                        cambios.append(f"{_txt(vecino)}: ya expandido")
                        continue
                if vecino not in frontera and vecino not in expandidos:
                    if modo == "greedy" and vecino in descubiertos:
                        cambios.append(f"{_txt(vecino)}: ya descubierto")
                        continue
                    frontera[vecino] = nuevo_g
                    padre[vecino] = actual
                    descubiertos.add(vecino)
                    cambios.append(f"{_txt(vecino)}: entra, g={_num(nuevo_g)}, padre {_txt(actual)}")
                elif modo != "greedy" and nuevo_g < frontera[vecino]:
                    cambios.append(f"{_txt(vecino)}: g {_num(frontera[vecino])} → {_num(nuevo_g)}, "
                                   f"nuevo padre {_txt(actual)}")
                    frontera[vecino] = nuevo_g
                    padre[vecino] = actual
                else:
                    cambios.append(f"{_txt(vecino)}: g={_num(nuevo_g)} no mejora, se mantiene")
        g_de[actual] = g_actual
        frontera_max = max(frontera_max, len(frontera))

        fila = {"Paso": len(pasos) + 1,
                "Frontera antes": antes,
                "Nodo extraído": _txt(actual),
                "Padre": _txt(padre[actual]) if padre[actual] is not None else "—"}
        if modo in ("ucs", "astar"):
            fila["g(n)"] = _num(g_actual)
        if modo in ("greedy", "astar"):
            fila["h(n)"] = _num(h[actual])
        if modo == "astar":
            fila["f(n)"] = _num(g_actual + h[actual])
        fila["Actualización de costos y padres"] = "; ".join(cambios) if cambios else (
            "— (objetivo)" if actual == objetivo else "sin vecinos nuevos")
        fila["Frontera después"] = mostrar_frontera(frontera)
        pasos.append(fila)
        if actual == objetivo:
            break

    return _resultado(nombre, grafo, inicio, objetivo, padre, orden, pasos, reloj,
                      len(descubiertos), frontera_max, criterio)


def ucs(grafo, inicio, objetivo, heuristica=None):
    """Búsqueda de costo uniforme (Semana 6, Clase 3)."""
    return _busqueda_prioridad("UCS", grafo, inicio, objetivo, None, "ucs")


# ----------------------------------------------------------------------------
# Greedy Best-First Search (Semana 7, Clase 2): prioridad = h(n)
# Misma estructura que el cuaderno Semana_7_Clase_2_Greedy.ipynb:
#   frontera = heapq con pares (h(n), nodo); visitados se marca AL DESCUBRIR;
#   padre se guarda al descubrir y no cambia; tabla Paso | Extrae | N(x) | h(v) | Frontera actual.
# Los costos de las aristas NO se usan para decidir; solo para el costo real de la ruta al final.
# ----------------------------------------------------------------------------
def greedy(grafo, inicio, objetivo, heuristica=None):
    """Greedy Best-First Search: extrae siempre el nodo con menor h(n)."""
    nombre, criterio = "Greedy", "Cola de prioridad por h(n): (h(n), nodo)"
    reloj = time.perf_counter()
    error = _validar(grafo, inicio, objetivo, heuristica, True, nombre)
    if error:
        return _error(nombre, grafo, inicio, objetivo, error, criterio)

    def mostrar_frontera(frontera):
        # Igual que en clase: B(4), A(6) ordenada de menor a mayor h(n)
        return "[" + ", ".join(f"{_txt(nodo)}({_num(h)})" for h, nodo in sorted(frontera)) + "]"

    frontera = [(heuristica[inicio], inicio)]
    heapq.heapify(frontera)
    visitados = {inicio}            # evita repetir nodos (se marca al descubrir)
    padre = {inicio: None}          # sirve para reconstruir la ruta
    orden_procesamiento = []        # columna "Extrae"
    historial = [{"Paso": 0, "Extrae": "—", "Padre": "—", "N(x)": "—", "h(v)": "—",
                  "Frontera actual": mostrar_frontera(frontera)}]
    frontera_max, paso = 1, 0

    while frontera:
        h_actual, actual = heapq.heappop(frontera)       # extraer el menor h(n)
        orden_procesamiento.append(actual)
        paso += 1
        if actual == objetivo:                           # si es la meta, terminamos
            historial.append({"Paso": paso, "Extrae": _txt(actual), "Padre": _padre_txt(padre, actual), "N(x)": "—",
                              "h(v)": "objetivo", "Frontera actual": "TERMINAR"})
            break
        vecinos_nuevos, valores_h = [], []
        for vecino in grafo[actual]:                     # vecinos en el orden del archivo
            if vecino not in visitados:
                visitados.add(vecino)
                padre[vecino] = actual
                heapq.heappush(frontera, (heuristica[vecino], vecino))
                vecinos_nuevos.append(_txt(vecino))
                valores_h.append(f"h({_txt(vecino)})={_num(heuristica[vecino])}")
        frontera_max = max(frontera_max, len(frontera))
        historial.append({"Paso": paso, "Extrae": _txt(actual), "Padre": _padre_txt(padre, actual),
                          "N(x)": ", ".join(vecinos_nuevos) if vecinos_nuevos else "—",
                          "h(v)": ", ".join(valores_h) if valores_h else "—",
                          "Frontera actual": mostrar_frontera(frontera)})

    return _resultado(nombre, grafo, inicio, objetivo, padre, orden_procesamiento, historial, reloj,
                      len(visitados), frontera_max, criterio)


# ----------------------------------------------------------------------------
# A* (Semana 8, Clase 1): prioridad f(n) = g(n) + h(n)
# Misma estructura que el cuaderno Semana_8_Clase_1_A_Estrella.ipynb:
#   frontera = heapq con (f(n), h(n), nodo) -> menor f; si empata, menor h;
#   g = mejor costo acumulado conocido; padre se actualiza si nuevo_g < g(vecino);
#   procesados evita volver a expandir un nodo ya extraído;
#   termina cuando el objetivo es EXTRAÍDO (no cuando aparece como vecino);
#   tabla Paso | Extrae | N(x) | g(v) | h(v) | f(v)=g+h | Frontera actual.
# ----------------------------------------------------------------------------
def a_estrella(grafo, inicio, objetivo, heuristica=None):
    """A*: extrae siempre el menor f(n) = g(n) + h(n); empate -> menor h(n)."""
    nombre, criterio = "A*", "Cola de prioridad por f(n) = g(n) + h(n): (f(n), h(n), nodo)"
    reloj = time.perf_counter()
    error = _validar(grafo, inicio, objetivo, heuristica, True, nombre)
    if error:
        return _error(nombre, grafo, inicio, objetivo, error, criterio)

    def mostrar_frontera(frontera):
        # Igual que en clase: B(f=8), A(f=8) ordenada por f y luego por h
        return "[" + ", ".join(f"{_txt(nodo)}(f={_num(f)})" for f, h, nodo in sorted(frontera)) + "]"

    g = {inicio: 0}
    padre = {inicio: None}
    procesados = set()
    orden_procesamiento = []
    frontera = [(g[inicio] + heuristica[inicio], heuristica[inicio], inicio)]
    heapq.heapify(frontera)
    historial = [{"Paso": 0, "Extrae": "—", "Padre": "—", "N(x)": "—", "g(v)": "—", "h(v)": "—", "f(v)=g+h": "—",
                  "Actualización de padres": "—", "Frontera actual": mostrar_frontera(frontera)}]
    frontera_max, paso = 1, 0

    while frontera:
        f_actual, h_actual, actual = heapq.heappop(frontera)   # menor f; h desempata
        if actual in procesados:                               # entrada repetida: se ignora
            continue
        procesados.add(actual)
        orden_procesamiento.append(actual)
        paso += 1
        if actual == objetivo:                                 # A* termina al EXTRAER el objetivo
            historial.append({"Paso": paso, "Extrae": _txt(actual), "Padre": _padre_txt(padre, actual), "N(x)": "—",
                              "g(v)": "—", "h(v)": "objetivo", "f(v)=g+h": "—",
                              "Actualización de padres": "— (objetivo)", "Frontera actual": "TERMINAR"})
            break
        vecinos_registro, valores_g, valores_h, valores_f, padres_nuevos = [], [], [], [], []
        for vecino, costo_arista in grafo[actual].items():
            nuevo_g = g[actual] + costo_arista
            v = _txt(vecino)
            vecinos_registro.append(v)
            valores_h.append(f"h({v})={_num(heuristica[vecino])}")
            if vecino not in g or nuevo_g < g[vecino]:         # primera ruta o una mejor
                g_anterior = g.get(vecino)
                g[vecino] = nuevo_g
                padre[vecino] = actual
                f_vecino = nuevo_g + heuristica[vecino]
                heapq.heappush(frontera, (f_vecino, heuristica[vecino], vecino))
                valores_g.append(f"g({v})={_num(nuevo_g)}" if g_anterior is None
                                 else f"g({v}): {_num(g_anterior)}→{_num(nuevo_g)}")
                valores_f.append(f"f({v})={_num(f_vecino)}")
                padres_nuevos.append(f"padre({v})={_txt(actual)}")
            else:                                              # el candidato no mejora
                valores_g.append(f"{v}: cand.{_num(nuevo_g)}, conserva {_num(g[vecino])}")
                valores_f.append(f"{v}: sin actualización")
        frontera_max = max(frontera_max, len({n for _, _, n in frontera if n not in procesados}))
        historial.append({"Paso": paso, "Extrae": _txt(actual), "Padre": _padre_txt(padre, actual),
                          "N(x)": ", ".join(vecinos_registro) if vecinos_registro else "—",
                          "g(v)": ", ".join(valores_g) if valores_g else "—",
                          "h(v)": ", ".join(valores_h) if valores_h else "—",
                          "f(v)=g+h": ", ".join(valores_f) if valores_f else "—",
                          "Actualización de padres": ", ".join(padres_nuevos) if padres_nuevos else "sin cambios",
                          "Frontera actual": mostrar_frontera(frontera)})

    resultado = _resultado(nombre, grafo, inicio, objetivo, padre, orden_procesamiento, historial, reloj,
                           len(g), frontera_max, criterio)
    resultado["g_final"] = {_txt(n): _num(c) for n, c in g.items()}   # mejor g(n) conocido
    return resultado


ALGORITMOS_BUSQUEDA = {"BFS": bfs, "DFS": dfs, "UCS": ucs, "Greedy": greedy, "A*": a_estrella}


def ejecutar_busqueda(nombre, entrada):
    """Corre un algoritmo de ruta con la 'entrada' que arma inferir()."""
    if nombre not in ALGORITMOS_BUSQUEDA:
        raise ValueError(f"Algoritmo de búsqueda desconocido: {nombre}")
    funcion = ALGORITMOS_BUSQUEDA[nombre]
    argumentos = (entrada["grafo"], entrada["inicio"], entrada["objetivo"], entrada.get("heuristica"))
    resultado = funcion(*argumentos)
    resultado["memoria_kb"] = medir_memoria_kb(funcion, *argumentos)
    return resultado


def medir_memoria_kb(funcion, *argumentos):
    """
    Memoria máxima (KB) que usa una ejecución, medida con tracemalloc (manual §9.3, complementaria).
    Se mide en una segunda ejecución idéntica para que tracemalloc no infle el tiempo reportado.
    """
    if tracemalloc.is_tracing():
        return None  # ya hay otra medición en curso; no se mezclan
    tracemalloc.start()
    try:
        funcion(*argumentos)
        _, pico = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    return round(pico / 1024, 1)
