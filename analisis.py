"""
analisis.py  -  Módulos 1 y 2 del sistema experto (carga, identificación y validación).

Función principal:
    analizar_json(contenido) -> dict      (formato exacto en la sección 11 de la planeación)

Funciones de apoyo que también usa el resto del equipo:
    cargar_archivo(ruta)                       -> str con el texto del archivo
    aplicar_direccion(analisis, dirigido)      -> análisis nuevo cuando el usuario responde P3
    construir_grafo_laberinto(matriz, ...)     -> grafo normalizado de un laberinto
    heuristica_manhattan(matriz, objetivo)     -> h(n) para laberintos de 4 movimientos unitarios

Idea clave: todo se convierte a un GRAFO NORMALIZADO {nodo: {vecino: costo}}.
  - Grafo sin costos  -> costo 1 en cada conexión (se avisa en pantalla).
  - Laberinto         -> nodos (fila, columna), vecinos arriba/abajo/izquierda/derecha.
Así los algoritmos de búsqueda no necesitan saber de dónde vino el problema.
"""

import copy
import heapq
import json
import math
from collections import deque

# Formatos reconocidos (manual del proyecto, sección 4)
FORMATO_GRAFO_SIMPLE = "grafo_simple"          # 4.1  {"A": ["B", "C"]}
FORMATO_GRAFO_PONDERADO = "grafo_ponderado"    # 4.2  {"A": {"B": 2}}
FORMATO_LABERINTO = "laberinto"                # 4.3  {"laberinto": [[0, 1], ...]}
FORMATO_GRAFO_HEURISTICA = "grafo_heuristica"  # 4.4  {"tipo": "grafo", "grafo": ..., "heuristica": ...}
FORMATO_OPTIMIZACION = "optimizacion"          # 4.5  {"tipo": "optimizacion", ...}

# Movimientos permitidos en un laberinto: (cambio de fila, cambio de columna)
MOVIMIENTOS_4 = [(-1, 0), (1, 0), (0, -1), (0, 1)]                 # arriba, abajo, izquierda, derecha
MOVIMIENTOS_8 = MOVIMIENTOS_4 + [(-1, -1), (-1, 1), (1, -1), (1, 1)]  # más diagonales

EJEMPLO_VALIDO = '{"A": ["B", "C"], "B": ["A"], "C": ["A"]}'


# ----------------------------------------------------------------------------
# Utilidades pequeñas
# ----------------------------------------------------------------------------
def _es_numero(valor):
    """True si es int o float finito. bool NO cuenta como número (True == 1 en Python)."""
    if isinstance(valor, bool):
        return False
    if isinstance(valor, (int, float)):
        return math.isfinite(valor)
    return False


def _resultado_vacio():
    """Estructura base de la salida de analizar_json(); siempre tiene todas las claves."""
    return {
        "estado": "invalido",
        "formato": None,
        "errores": [],
        "avisos": [],
        "hechos": {
            "estructura": None,
            "dirigido": None,
            "es_arbol": False,
            "conexo": False,
            "raiz": None,
            "tiene_costos": False,
            "costos_no_negativos": False,
            "costos_iguales": False,
            "tiene_heuristica": False,
            "objetivo_heuristica": None,
            "heuristica_admisible": None,
            "heuristica_manhattan": False,
            "num_nodos": 0,
            "num_aristas": 0,
            "nodos": [],
        },
        "problema": {
            "grafo": None,
            "heuristica": None,
            "laberinto": None,
            "optimizacion": None,
        },
        "resumen": "",
    }


def cargar_archivo(ruta):
    """Lee el archivo subido en la interfaz y devuelve su texto (UTF-8)."""
    with open(ruta, "r", encoding="utf-8-sig") as archivo:
        return archivo.read()


# ----------------------------------------------------------------------------
# Módulo 1: lectura del JSON
# ----------------------------------------------------------------------------
def _leer_json(contenido, resultado):
    """Convierte el texto en un objeto de Python. Devuelve None y anota el error si falla."""
    if isinstance(contenido, dict):
        return contenido
    if isinstance(contenido, bytes):
        try:
            contenido = contenido.decode("utf-8-sig")
        except UnicodeDecodeError:
            resultado["errores"].append("El archivo no está en texto UTF-8. Guárdalo como .json en UTF-8.")
            return None
    if not isinstance(contenido, str) or not contenido.strip():
        resultado["errores"].append("El archivo está vacío. Sube un archivo .json con datos.")
        return None
    try:
        return json.loads(contenido)
    except json.JSONDecodeError as error:
        explicaciones = {
            "Expecting ',' delimiter": "falta una coma entre dos elementos",
            "Expecting property name enclosed in double quotes": "un nombre no está entre comillas dobles o sobra una coma",
            "Expecting value": "falta un valor o sobra una coma",
            "Extra data": "hay texto después de la llave final",
            "Expecting ':' delimiter": "faltan los dos puntos entre un nombre y su valor",
        }
        motivo = explicaciones.get(error.msg, error.msg)
        resultado["errores"].append(
            f"El JSON está mal formado en la línea {error.lineno}, columna {error.colno}: {motivo}. "
            "Revisa comas, comillas dobles y llaves."
        )
        return None


# ----------------------------------------------------------------------------
# Listas de pares [vecino, costo] (manual §4.4 escrito como JSON)
# ----------------------------------------------------------------------------
def _es_lista_de_pares(valor):
    """True si es una lista no vacía de pares [vecino, costo] con el vecino como texto."""
    return (isinstance(valor, list) and len(valor) > 0
            and all(isinstance(par, list) and len(par) == 2 and isinstance(par[0], str) for par in valor))


def _pares_a_diccionario(grafo_crudo, resultado):
    """
    El manual (§4.4) escribe el grafo como "S": [("A", 2), ("B", 4)]. En JSON no hay tuplas,
    así que llega como "S": [["A", 2], ["B", 4]]. Si TODOS los nodos con vecinos usan pares,
    se convierte a {"S": {"A": 2, "B": 4}} (grafo ponderado). Una lista vacía [] = sin vecinos.
    Si no hay pares, se devuelve igual que llegó.
    """
    if not isinstance(grafo_crudo, dict):
        return grafo_crudo
    valores = list(grafo_crudo.values())
    if not any(_es_lista_de_pares(v) for v in valores):
        return grafo_crudo
    if not all(isinstance(v, list) and (len(v) == 0 or _es_lista_de_pares(v)) for v in valores):
        return grafo_crudo  # mezcla de formatos: la validación normal explica el error
    convertido = {}
    for nodo, pares in grafo_crudo.items():
        convertido[nodo] = {}
        for vecino, costo in pares:
            if vecino in convertido[nodo]:
                resultado["avisos"].append(f"El vecino '{vecino}' aparece repetido en '{nodo}'; se toma el último costo.")
            convertido[nodo][vecino] = costo
    resultado["avisos"].append("Las listas de pares [vecino, costo] se leyeron como grafo ponderado (formato del manual §4.4).")
    return convertido


def _normalizar_pares(datos, resultado):
    """Aplica _pares_a_diccionario al grafo suelto o a la clave "grafo"."""
    if not isinstance(datos, dict) or "laberinto" in datos or datos.get("tipo") == "optimizacion":
        return datos
    if "grafo" in datos:
        datos = dict(datos)
        datos["grafo"] = _pares_a_diccionario(datos["grafo"], resultado)
        return datos
    return _pares_a_diccionario(datos, resultado)


# ----------------------------------------------------------------------------
# Módulo 2: identificación del formato
# ----------------------------------------------------------------------------
def _detectar_formato(datos, resultado):
    """Decide cuál de los 5 formatos del manual es. Devuelve el nombre o None si no encaja."""
    if not isinstance(datos, dict):
        resultado["errores"].append(
            "El JSON debe ser un objeto entre llaves { }, no una lista ni un valor suelto. "
            f"Ejemplo válido: {EJEMPLO_VALIDO}"
        )
        return None
    if len(datos) == 0:
        resultado["errores"].append(f"El JSON no tiene nodos ni datos. Ejemplo válido: {EJEMPLO_VALIDO}")
        return None

    if "laberinto" in datos:
        return FORMATO_LABERINTO
    if datos.get("tipo") == "optimizacion":
        return FORMATO_OPTIMIZACION
    if "grafo" in datos:
        # Formato estructurado 4.4 (con o sin heurística)
        return FORMATO_GRAFO_HEURISTICA

    valores = list(datos.values())
    if all(isinstance(v, list) for v in valores):
        return FORMATO_GRAFO_SIMPLE
    if all(isinstance(v, dict) for v in valores):
        return FORMATO_GRAFO_PONDERADO

    resultado["errores"].append(
        "No se reconoce el formato: en un grafo todos los nodos deben tener una lista de vecinos "
        '(["B", "C"]) o todos un diccionario de costos ({"B": 2}). No se pueden mezclar. '
        "Formatos admitidos: grafo sin costos, grafo ponderado, laberinto, grafo con heurística y optimización."
    )
    return None


# ----------------------------------------------------------------------------
# Validación y normalización de grafos (formatos 4.1, 4.2 y 4.4)
# ----------------------------------------------------------------------------
def _normalizar_grafo(grafo_crudo, resultado):
    """
    Revisa nodos, vecinos y costos. Devuelve (grafo_normalizado, tiene_costos)
    o (None, False) si hay errores. Los errores dicen el dato exacto a corregir.
    """
    errores = resultado["errores"]
    if not isinstance(grafo_crudo, dict) or len(grafo_crudo) == 0:
        errores.append('La clave "grafo" debe ser un diccionario con al menos un nodo.')
        return None, False

    valores = list(grafo_crudo.values())
    if all(isinstance(v, list) for v in valores):
        tiene_costos = False
    elif all(isinstance(v, dict) for v in valores):
        tiene_costos = True
    else:
        errores.append("En el grafo todos los nodos deben usar listas de vecinos o todos diccionarios de costos; no mezcles.")
        return None, False

    nodos = set(grafo_crudo.keys())
    grafo = {}
    for nodo, vecinos in grafo_crudo.items():
        if str(nodo).strip() == "":
            errores.append("Hay un nodo con nombre vacío.")
            continue
        grafo[nodo] = {}
        if tiene_costos:
            pares = list(vecinos.items())
        else:
            pares = []
            for vecino in vecinos:
                if not isinstance(vecino, str):
                    errores.append(f"El vecino {vecino!r} de '{nodo}' debe ser texto entre comillas, por ejemplo \"B\".")
                    continue
                if vecino in grafo[nodo]:
                    resultado["avisos"].append(f"El vecino '{vecino}' aparece repetido en '{nodo}'; se toma una vez.")
                pares.append((vecino, 1))  # sin costos explícitos -> costo unitario

        for vecino, costo in pares:
            if vecino not in nodos:
                errores.append(
                    f"El vecino '{vecino}' de '{nodo}' no existe como nodo. "
                    f"Agrega \"{vecino}\" como nodo o corrige el nombre."
                )
                continue
            if not _es_numero(costo):
                errores.append(f"El costo de {nodo}->{vecino} debe ser un número; se recibió {costo!r}.")
                continue
            if costo < 0:
                errores.append(f"El costo de {nodo}->{vecino} es negativo ({costo}); UCS y A* requieren costos >= 0.")
                continue
            if vecino == nodo:
                resultado["avisos"].append(f"'{nodo}' se conecta consigo mismo; esa conexión no aporta a una ruta.")
            grafo[nodo][vecino] = costo

    if errores:
        return None, False
    return grafo, tiene_costos


def _analizar_direccion(grafo):
    """
    Revisa la reciprocidad. Si cada A->B tiene su B->A con el mismo costo,
    el grafo es compatible con no dirigido (False). Si no, no se puede confirmar
    la intención (None = ambiguo, se pregunta en el módulo 3).
    Devuelve (dirigido, lista_de_conexiones_sin_regreso).
    """
    sin_regreso = []
    for nodo, vecinos in grafo.items():
        for vecino, costo in vecinos.items():
            if grafo.get(vecino, {}).get(nodo) != costo:
                sin_regreso.append(f"{nodo}->{vecino}")
    return (False if not sin_regreso else None), sin_regreso


def _completar_no_dirigido(grafo, resultado):
    """Agrega las conexiones de regreso cuando el grafo se declara no dirigido."""
    completo = {nodo: dict(vecinos) for nodo, vecinos in grafo.items()}
    for nodo, vecinos in grafo.items():
        for vecino, costo in vecinos.items():
            costo_regreso = grafo[vecino].get(nodo)
            if costo_regreso is not None and costo_regreso != costo:
                resultado["errores"].append(
                    f"El grafo es no dirigido pero {nodo}->{vecino} cuesta {costo} y {vecino}->{nodo} cuesta "
                    f"{costo_regreso}. Usa el mismo costo en ambos sentidos o declara el grafo como dirigido."
                )
            completo[vecino][nodo] = costo
    return completo


def _vista_no_dirigida(grafo):
    """Conjunto de aristas sin dirección y vecinos sin dirección (para conectividad y ciclos)."""
    adyacencia = {nodo: set() for nodo in grafo}
    aristas = set()
    for nodo, vecinos in grafo.items():
        for vecino in vecinos:
            if vecino == nodo:
                continue
            adyacencia[nodo].add(vecino)
            adyacencia[vecino].add(nodo)
            aristas.add(frozenset((nodo, vecino)))
    return adyacencia, aristas


def _es_conexo(adyacencia):
    """BFS sobre la vista no dirigida: ¿se llega a todos los nodos desde el primero?"""
    if not adyacencia:
        return False
    inicio = next(iter(adyacencia))
    visitados = {inicio}
    fila = deque([inicio])
    while fila:
        actual = fila.popleft()
        for vecino in adyacencia[actual]:
            if vecino not in visitados:
                visitados.add(vecino)
                fila.append(vecino)
    return len(visitados) == len(adyacencia)


def _revisar_arbol(grafo, dirigido):
    """
    Árbol = conexo y sin ciclos en la vista no dirigida (aristas = nodos - 1).
    Si el grafo es dirigido, además debe tener una sola raíz y un padre por nodo.
    Devuelve (es_arbol, conexo, raiz).
    """
    adyacencia, aristas = _vista_no_dirigida(grafo)
    conexo = _es_conexo(adyacencia)
    es_arbol = conexo and len(aristas) == len(grafo) - 1
    raiz = None
    if es_arbol and dirigido is not False:
        padres = {nodo: 0 for nodo in grafo}
        for nodo, vecinos in grafo.items():
            for vecino in vecinos:
                padres[vecino] += 1
        raices = [nodo for nodo, cantidad in padres.items() if cantidad == 0]
        un_padre = all(cantidad <= 1 for cantidad in padres.values())
        if len(raices) == 1 and un_padre:
            raiz = raices[0]
        elif dirigido is True:
            es_arbol = False  # dirigido sin raíz única: no es árbol
    return es_arbol, conexo, raiz


def _costos_reales_al_objetivo(grafo, objetivo):
    """Costo mínimo real de cada nodo al objetivo (Dijkstra sobre el grafo invertido)."""
    invertido = {nodo: {} for nodo in grafo}
    for nodo, vecinos in grafo.items():
        for vecino, costo in vecinos.items():
            invertido[vecino][nodo] = costo
    distancia = {objetivo: 0}
    cola = [(0, str(objetivo), objetivo)]
    while cola:
        costo_actual, _, actual = heapq.heappop(cola)
        if costo_actual > distancia.get(actual, math.inf):
            continue
        for vecino, costo in invertido[actual].items():
            nuevo = costo_actual + costo
            if nuevo < distancia.get(vecino, math.inf):
                distancia[vecino] = nuevo
                heapq.heappush(cola, (nuevo, str(vecino), vecino))
    return distancia


def _validar_heuristica(datos, grafo, resultado):
    """Revisa la heurística del formato 4.4. Devuelve (heuristica, objetivo, utilizable, admisible)."""
    heuristica_cruda = datos.get("heuristica")
    objetivo = datos.get("objetivo_heuristica")
    if heuristica_cruda is None:
        return None, None, False, None

    if not isinstance(heuristica_cruda, dict):
        resultado["errores"].append('La clave "heuristica" debe ser un diccionario {"nodo": valor}.')
        return None, None, False, None
    if objetivo is None:
        # Como en el ejemplo del manual (§4.4), que no nombra el destino: si un solo nodo
        # tiene h = 0, ese es el objetivo para el que se calculó h(n). Se avisa en pantalla.
        ceros = [n for n, v in heuristica_cruda.items() if _es_numero(v) and v == 0]
        if len(ceros) != 1:
            resultado["errores"].append('Falta "objetivo_heuristica": el nodo destino para el que se calculó h(n). '
                                        "No se puede deducir porque no hay exactamente un nodo con h = 0.")
            return None, None, False, None
        objetivo = ceros[0]
        resultado["avisos"].append(f'Sin "objetivo_heuristica": se toma {objetivo} porque es el único nodo con h = 0.')
    if objetivo not in grafo:
        resultado["errores"].append(f'"objetivo_heuristica" es "{objetivo}", pero ese nodo no existe en el grafo.')
        return None, None, False, None

    heuristica = {}
    for nodo, valor in heuristica_cruda.items():
        if nodo not in grafo:
            resultado["errores"].append(f"La heurística tiene el nodo '{nodo}', que no existe en el grafo.")
        elif not _es_numero(valor) or valor < 0:
            resultado["errores"].append(f"h({nodo}) debe ser un número >= 0; se recibió {valor!r}.")
        else:
            heuristica[nodo] = valor
    if resultado["errores"]:
        return None, None, False, None

    faltantes = [nodo for nodo in grafo if nodo not in heuristica]
    if faltantes:
        resultado["avisos"].append(
            f"Falta h(n) para: {', '.join(map(str, faltantes))}. Greedy y A* no se podrán ejecutar hasta completarla."
        )
        return heuristica, objetivo, False, None
    if heuristica[objetivo] != 0:
        resultado["avisos"].append(f"h({objetivo}) debería ser 0 porque es el objetivo; vale {heuristica[objetivo]}.")

    # Admisible = nunca sobreestima el costo real al objetivo (condición para que A* sea óptimo)
    costo_real = _costos_reales_al_objetivo(grafo, objetivo)
    sobreestima = [
        f"h({nodo})={heuristica[nodo]} > costo real {costo_real[nodo]}"
        for nodo in grafo
        if nodo in costo_real and heuristica[nodo] > costo_real[nodo]
    ]
    if sobreestima:
        resultado["avisos"].append(
            "La heurística NO es admisible (sobreestima): " + "; ".join(sobreestima)
            + ". A* podría no encontrar la ruta de menor costo."
        )
    return heuristica, objetivo, True, not sobreestima


def _analizar_grafo(datos, formato, resultado):
    """Formatos 4.1, 4.2 y 4.4: valida, normaliza y calcula los hechos."""
    hechos = resultado["hechos"]
    if formato == FORMATO_GRAFO_HEURISTICA:
        grafo_crudo = datos.get("grafo")
        if datos.get("tipo", "grafo") != "grafo":
            resultado["errores"].append(f'"tipo" debe ser "grafo" en este formato; se recibió {datos.get("tipo")!r}.')
        claves_conocidas = {"tipo", "dirigido", "grafo", "objetivo_heuristica", "heuristica"}
        extra = [c for c in datos if c not in claves_conocidas]
        if extra:
            resultado["avisos"].append(f"Se ignoran claves no reconocidas: {', '.join(extra)}.")
        dirigido_declarado = datos.get("dirigido")
        if dirigido_declarado is not None and not isinstance(dirigido_declarado, bool):
            resultado["errores"].append('"dirigido" debe ser true o false (sin comillas).')
            dirigido_declarado = None
    else:
        grafo_crudo = datos
        dirigido_declarado = None

    grafo, tiene_costos = _normalizar_grafo(grafo_crudo, resultado)
    if grafo is None or resultado["errores"]:
        return

    # Dirección: lo declarado manda; si no se declaró, se deduce o queda ambiguo
    if dirigido_declarado is None:
        dirigido, sin_regreso = _analizar_direccion(grafo)
        if dirigido is None:
            muestra = ", ".join(sin_regreso[:5]) + ("..." if len(sin_regreso) > 5 else "")
            total = sum(len(v) for v in grafo.values())
            if len(sin_regreso) == total:
                resultado["avisos"].append(
                    f"Ninguna de las {total} conexiones tiene regreso ({muestra}): lo más probable es que el grafo "
                    "sea DIRIGIDO, pero el archivo no lo declara. Se preguntará al usuario para confirmarlo."
                )
            else:
                resultado["avisos"].append(
                    f"No se puede confirmar si el grafo es dirigido: hay conexiones sin regreso ({muestra}). "
                    "Se preguntará al usuario."
                )
        else:
            resultado["avisos"].append("Todas las conexiones tienen regreso: se interpreta como grafo NO dirigido.")
    else:
        dirigido = dirigido_declarado
        if dirigido is False:
            grafo = _completar_no_dirigido(grafo, resultado)
            if resultado["errores"]:
                return

    _llenar_hechos_grafo(grafo, dirigido, tiene_costos, resultado)

    if formato == FORMATO_GRAFO_HEURISTICA:
        heuristica, objetivo, utilizable, admisible = _validar_heuristica(datos, grafo, resultado)
        if resultado["errores"]:
            return
        resultado["problema"]["heuristica"] = heuristica
        hechos["tiene_heuristica"] = utilizable
        hechos["objetivo_heuristica"] = objetivo
        hechos["heuristica_admisible"] = admisible
        if heuristica is None:
            resultado["formato"] = FORMATO_GRAFO_PONDERADO if tiene_costos else FORMATO_GRAFO_SIMPLE
            resultado["avisos"].append("El archivo no trae heurística: Greedy y A* no estarán disponibles.")


def _llenar_hechos_grafo(grafo, dirigido, tiene_costos, resultado):
    """Calcula los hechos de un grafo ya validado y lo guarda en el resultado."""
    hechos = resultado["hechos"]
    es_arbol, conexo, raiz = _revisar_arbol(grafo, dirigido)
    costos = [costo for vecinos in grafo.values() for costo in vecinos.values()]
    hechos.update({
        "estructura": "arbol" if es_arbol else "grafo",
        "dirigido": dirigido,
        "es_arbol": es_arbol,
        "conexo": conexo,
        "raiz": raiz,
        "tiene_costos": tiene_costos,
        "costos_no_negativos": all(c >= 0 for c in costos),
        "costos_iguales": len(set(costos)) <= 1,
        "num_nodos": len(grafo),
        "num_aristas": len(costos) if dirigido else len(_vista_no_dirigida(grafo)[1]),
        "nodos": list(grafo.keys()),
    })
    if not conexo:
        resultado["avisos"].append("El grafo no es conexo: algunos nodos no se pueden alcanzar entre sí.")
    if not tiene_costos:
        resultado["avisos"].append("Sin costos explícitos: UCS usará costo 1 por conexión.")
    resultado["problema"]["grafo"] = grafo


def aplicar_direccion(analisis, dirigido):
    """
    Se llama cuando el usuario responde P3 (¿es dirigido?). Devuelve un análisis
    nuevo con el grafo y los hechos recalculados. No modifica el original.
    """
    if not isinstance(dirigido, bool):
        raise ValueError("dirigido debe ser True o False.")
    nuevo = copy.deepcopy(analisis)
    nuevo["errores"], nuevo["avisos"] = [], []
    grafo = analisis["problema"]["grafo"]
    if dirigido is False:
        grafo = _completar_no_dirigido(grafo, nuevo)
        if nuevo["errores"]:
            nuevo["estado"] = "invalido"
            nuevo["resumen"] = _crear_resumen(nuevo)
            return nuevo
        nuevo["avisos"].append("El usuario indicó grafo NO dirigido: se agregaron las conexiones de regreso.")
    else:
        nuevo["avisos"].append("El usuario indicó grafo dirigido: se respetan las direcciones del archivo.")
    _llenar_hechos_grafo(grafo, dirigido, analisis["hechos"]["tiene_costos"], nuevo)
    for clave in ("tiene_heuristica", "objetivo_heuristica", "heuristica_admisible"):
        nuevo["hechos"][clave] = analisis["hechos"][clave]
    nuevo["estado"] = "valido"
    nuevo["resumen"] = _crear_resumen(nuevo)
    return nuevo


# ----------------------------------------------------------------------------
# Laberinto (formato 4.3)
# ----------------------------------------------------------------------------
def construir_grafo_laberinto(matriz, movimientos=4, costo_movimiento=1):
    """Convierte la matriz (0 libre, 1 obstáculo) en grafo {(fila, col): {(fila, col): costo}}."""
    if movimientos not in (4, 8):
        raise ValueError("movimientos debe ser 4 u 8.")
    if not _es_numero(costo_movimiento) or costo_movimiento <= 0:
        raise ValueError("costo_movimiento debe ser un número mayor que 0.")
    direcciones = MOVIMIENTOS_4 if movimientos == 4 else MOVIMIENTOS_8
    filas, columnas = len(matriz), len(matriz[0])
    grafo = {}
    for f in range(filas):
        for c in range(columnas):
            if matriz[f][c] != 0:
                continue
            grafo[(f, c)] = {}
            for df, dc in direcciones:  # orden fijo: arriba, abajo, izquierda, derecha
                nf, nc = f + df, c + dc
                if 0 <= nf < filas and 0 <= nc < columnas and matriz[nf][nc] == 0:
                    grafo[(f, c)][(nf, nc)] = costo_movimiento
    return grafo


def heuristica_manhattan(matriz, objetivo):
    """h(n) = |fila - fila_obj| + |col - col_obj|. Admisible con 4 movimientos de costo 1."""
    fo, co = objetivo
    return {
        (f, c): abs(f - fo) + abs(c - co)
        for f in range(len(matriz))
        for c in range(len(matriz[0]))
        if matriz[f][c] == 0
    }


def _analizar_laberinto(datos, resultado):
    errores = resultado["errores"]
    matriz = datos.get("laberinto")
    extra = [c for c in datos if c != "laberinto"]
    if extra:
        resultado["avisos"].append(f"Se ignoran claves no reconocidas: {', '.join(extra)}.")
    if not isinstance(matriz, list) or len(matriz) == 0:
        errores.append('"laberinto" debe ser una lista de filas, por ejemplo [[0, 1], [0, 0]].')
        return
    if not all(isinstance(fila, list) for fila in matriz):
        errores.append("Cada fila del laberinto debe ser una lista entre corchetes [ ].")
        return
    columnas = len(matriz[0])
    if columnas == 0:
        errores.append("La primera fila del laberinto está vacía.")
        return
    for i, fila in enumerate(matriz):
        if len(fila) != columnas:
            errores.append(f"La fila {i} tiene {len(fila)} columnas; se esperaban {columnas} (como la fila 0).")
        for j, celda in enumerate(fila):
            if isinstance(celda, bool) or celda not in (0, 1):
                errores.append(f"La celda ({i}, {j}) vale {celda!r}; solo se permite 0 (libre) o 1 (obstáculo).")
    if errores:
        return

    grafo = construir_grafo_laberinto(matriz)
    if not grafo:
        errores.append("El laberinto no tiene celdas libres (0); no hay dónde iniciar.")
        return
    adyacencia, aristas = _vista_no_dirigida(grafo)
    resultado["problema"]["grafo"] = grafo
    resultado["problema"]["laberinto"] = matriz
    resultado["hechos"].update({
        "estructura": "laberinto",
        "dirigido": False,
        "es_arbol": False,
        "conexo": _es_conexo(adyacencia),
        "tiene_costos": False,
        "costos_no_negativos": True,
        "costos_iguales": True,
        "heuristica_manhattan": True,   # se calcula cuando se elige el objetivo
        "num_nodos": len(grafo),
        "num_aristas": len(aristas),
        "nodos": list(grafo.keys()),
    })
    resultado["avisos"].append(
        f"Laberinto de {len(matriz)} x {columnas} con {len(grafo)} celdas libres. "
        "Movimientos por defecto: 4 direcciones con costo 1 (se pueden cambiar en las preguntas)."
    )
    if not resultado["hechos"]["conexo"]:
        resultado["avisos"].append("Hay zonas del laberinto separadas: algunos objetivos podrían no tener camino.")


# ----------------------------------------------------------------------------
# Optimización (formato 4.5, opcional)
# ----------------------------------------------------------------------------
def _analizar_optimizacion(datos, resultado):
    errores = resultado["errores"]
    dominio = datos.get("dominio")
    valores = datos.get("valores_objetivo")
    if not isinstance(datos.get("problema"), str):
        errores.append('Falta "problema" (texto), por ejemplo "paisaje_discreto".')
    if not isinstance(dominio, dict) or not all(_es_numero(dominio.get(k)) for k in ("min", "max", "paso")):
        errores.append('"dominio" debe tener números "min", "max" y "paso", por ejemplo {"min": 0, "max": 10, "paso": 1}.')
        return
    if dominio["paso"] <= 0 or dominio["min"] >= dominio["max"]:
        errores.append('En "dominio" se necesita paso > 0 y min < max.')
        return
    if not isinstance(valores, list) or not all(_es_numero(v) for v in valores):
        errores.append('"valores_objetivo" debe ser una lista de números.')
        return
    esperados = round((dominio["max"] - dominio["min"]) / dominio["paso"]) + 1
    if len(valores) != esperados:
        errores.append(
            f'"valores_objetivo" tiene {len(valores)} valores, pero el dominio de {dominio["min"]} a '
            f'{dominio["max"]} con paso {dominio["paso"]} tiene {esperados} puntos.'
        )
        return
    resultado["problema"]["optimizacion"] = datos
    resultado["hechos"].update({"estructura": "optimizacion", "num_nodos": len(valores)})
    resultado["avisos"].append(f"Problema de optimización con {len(valores)} soluciones posibles.")


# ----------------------------------------------------------------------------
# Resumen para la interfaz ("datos detectados")
# ----------------------------------------------------------------------------
def _crear_resumen(resultado):
    if resultado["estado"] == "invalido":
        return "Archivo inválido. Corrige: " + " | ".join(resultado["errores"])
    h = resultado["hechos"]
    nombres = {
        FORMATO_GRAFO_SIMPLE: "grafo sin costos",
        FORMATO_GRAFO_PONDERADO: "grafo ponderado",
        FORMATO_GRAFO_HEURISTICA: "grafo con heurística",
        FORMATO_LABERINTO: "laberinto",
        FORMATO_OPTIMIZACION: "problema de optimización",
    }
    partes = [f"Formato: {nombres[resultado['formato']]}"]
    if h["estructura"] in ("grafo", "arbol"):
        direccion = {True: "dirigido", False: "no dirigido", None: "con dirección por confirmar"}[h["dirigido"]]
        detalle = f"{'Árbol' if h['es_arbol'] else 'Grafo'} {direccion}, {h['num_nodos']} nodos, {h['num_aristas']} aristas, "
        detalle += "con costos" if h["tiene_costos"] else "sin costos (costo 1)"
        if h["tiene_heuristica"]:
            adm = {True: "admisible", False: "NO admisible", None: "sin verificar"}[h["heuristica_admisible"]]
            detalle += f", heurística hacia {h['objetivo_heuristica']} ({adm})"
        partes.append(detalle)
    elif h["estructura"] == "laberinto":
        partes.append(f"{h['num_nodos']} celdas libres, Manhattan disponible")
    return ". ".join(partes) + "."


# ----------------------------------------------------------------------------
# Función principal
# ----------------------------------------------------------------------------
def analizar_json(contenido):
    """
    Módulos 1 y 2. Recibe el texto del archivo (str, bytes o dict ya leído) y devuelve
    el diccionario del contrato. Nunca lanza excepciones por datos del usuario:
    los problemas van en "errores" (inválido) o "avisos".
    """
    resultado = _resultado_vacio()
    datos = _leer_json(contenido, resultado)
    datos = _normalizar_pares(datos, resultado)
    if datos is not None:
        formato = _detectar_formato(datos, resultado)
        resultado["formato"] = formato
        if formato == FORMATO_LABERINTO:
            _analizar_laberinto(datos, resultado)
        elif formato == FORMATO_OPTIMIZACION:
            _analizar_optimizacion(datos, resultado)
        elif formato is not None:
            _analizar_grafo(datos, formato, resultado)

    if resultado["errores"]:
        resultado["estado"] = "invalido"
        resultado["problema"] = _resultado_vacio()["problema"]
    elif resultado["hechos"]["dirigido"] is None and resultado["hechos"]["estructura"] in ("grafo", "arbol"):
        resultado["estado"] = "ambiguo"
    else:
        resultado["estado"] = "valido"
    resultado["resumen"] = _crear_resumen(resultado)
    return resultado


def agregar_heuristica(analisis, contenido):
    """
    Se llama cuando el usuario carga una heurística aparte (pregunta R4).
    contenido: texto JSON {"objetivo_heuristica": "H", "heuristica": {"A": 3, ...}}.
    Devuelve un análisis nuevo; si la heurística tiene errores, van en "errores"
    y el análisis conserva estado "invalido" solo para esa carga (el grafo no se pierde).
    """
    nuevo = copy.deepcopy(analisis)
    nuevo["errores"], nuevo["avisos"] = [], []
    datos = _leer_json(contenido, nuevo)
    grafo = analisis["problema"]["grafo"]
    if datos is None or grafo is None or analisis["hechos"]["estructura"] not in ("grafo", "arbol"):
        if grafo is None or analisis["hechos"]["estructura"] not in ("grafo", "arbol"):
            nuevo["errores"].append("Solo se puede cargar h(n) para un grafo o árbol válido.")
        nuevo["estado"] = "invalido"
        return nuevo
    if not isinstance(datos, dict):
        nuevo["errores"].append('La heurística debe ser {"objetivo_heuristica": "H", "heuristica": {...}}.')
        nuevo["estado"] = "invalido"
        return nuevo
    heuristica, objetivo, utilizable, admisible = _validar_heuristica(datos, grafo, nuevo)
    if nuevo["errores"] or heuristica is None:
        if not nuevo["errores"]:
            nuevo["errores"].append('Falta la clave "heuristica".')
        nuevo["estado"] = "invalido"
        return nuevo
    nuevo["problema"]["heuristica"] = heuristica
    nuevo["hechos"].update({
        "tiene_heuristica": utilizable,
        "objetivo_heuristica": objetivo,
        "heuristica_admisible": admisible,
    })
    nuevo["formato"] = FORMATO_GRAFO_HEURISTICA
    nuevo["estado"] = "ambiguo" if nuevo["hechos"]["dirigido"] is None else "valido"
    nuevo["avisos"].append(f"Heurística cargada hacia {objetivo}.")
    nuevo["resumen"] = _crear_resumen(nuevo)
    return nuevo
