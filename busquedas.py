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

Convenciones de clase (Semana 6):
  - BFS usa una fila FIFO, DFS una pila LIFO, UCS/Greedy/A* una cola de prioridad.
  - BFS y DFS marcan un nodo como visitado AL ENTRAR a la frontera.
  - UCS, Greedy y A* lo marcan al SALIR (expandirlo), porque un costo puede mejorar después.
  - Los vecinos se revisan en el orden del archivo. DFS los mete a la pila al revés
    para que salgan en ese mismo orden.
  - Empates en la cola de prioridad: sale el que entró primero.
"""

import time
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


def greedy(grafo, inicio, objetivo, heuristica=None):
    """Greedy Best-First Search: expande siempre el menor h(n)."""
    return _busqueda_prioridad("Greedy", grafo, inicio, objetivo, heuristica, "greedy")


def a_estrella(grafo, inicio, objetivo, heuristica=None):
    """A*: expande siempre el menor f(n) = g(n) + h(n)."""
    return _busqueda_prioridad("A*", grafo, inicio, objetivo, heuristica, "astar")


ALGORITMOS_BUSQUEDA = {"BFS": bfs, "DFS": dfs, "UCS": ucs, "Greedy": greedy, "A*": a_estrella}


def ejecutar_busqueda(nombre, entrada):
    """Corre un algoritmo de ruta con la 'entrada' que arma inferir()."""
    if nombre not in ALGORITMOS_BUSQUEDA:
        raise ValueError(f"Algoritmo de búsqueda desconocido: {nombre}")
    return ALGORITMOS_BUSQUEDA[nombre](entrada["grafo"], entrada["inicio"], entrada["objetivo"],
                                       entrada.get("heuristica"))
