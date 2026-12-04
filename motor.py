"""
motor.py  -  Módulos 3 y 4 del sistema experto (preguntas dinámicas e inferencia simbólica).

    preguntas_pendientes(analisis, respuestas) -> lista de preguntas que faltan (Gradio solo las dibuja)
    inferir(analisis, respuestas)              -> plan del experimento con reglas activadas

Partes del sistema experto en este archivo:
    BASE_REGLAS  = base de conocimiento: cada regla IF-THEN con su fundamento técnico.
    FICHAS       = qué necesita y qué garantiza cada algoritmo.
    inferir()    = motor de inferencia: compara los hechos con las reglas y decide.

Las reglas son las aprobadas en la sección 5 de la planeación (24 nov):
    V1-V5 validación, C1-C6 compatibilidad técnica, E1-E7 pertinencia y contraste.
"""

from analisis import aplicar_direccion, construir_grafo_laberinto, heuristica_manhattan

ALGORITMOS = ["BFS", "DFS", "UCS", "Greedy", "A*", "Hill Climbing", "Algoritmo genético"]

METAS = {
    "pocos_pasos": "Camino de pocos pasos",
    "costo_minimo": "Camino de menor costo",
    "explorar": "Comparar estrategias de exploración",
    "heuristicas": "Evaluar heurísticas",
    "optimizar": "Optimizar un valor (maximizar o minimizar)",
}
METAS_DE_RUTA = ("pocos_pasos", "costo_minimo", "explorar", "heuristicas")

# Valores sugeridos para los parámetros (el usuario los puede cambiar)
SUGERIDOS = {
    "movimientos": 4, "costo_movimiento": 1,
    "laterales": 3, "reinicios": 50, "iter_max": 100, "semilla": 7,
    "poblacion": 20, "generaciones": 30, "prob_mutacion": 0.1,
}

# ----------------------------------------------------------------------------
# Base de conocimiento: reglas IF-THEN con fundamento técnico
# ----------------------------------------------------------------------------
BASE_REGLAS = {
    # Validación
    "V1": {"si": "El JSON está mal formado o no coincide con ningún formato",
           "entonces": "Archivo inválido: mostrar qué corregir y no ejecutar",
           "fundamento": "Sin una estructura reconocida no existe un espacio de estados que recorrer."},
    "V2": {"si": "Hay vecinos inexistentes, costos no numéricos o negativos, o filas irregulares",
           "entonces": "Archivo inválido, señalando el dato exacto",
           "fundamento": "Los algoritmos fallarían o reportarían rutas que no existen."},
    "V3": {"si": "No se puede confirmar si el grafo es dirigido",
           "entonces": "Ambiguo: preguntar al usuario (P3)",
           "fundamento": "La dirección cambia los vecinos de cada nodo y, por tanto, las rutas posibles."},
    "V4": {"si": "El inicio o el objetivo no existen, son el mismo, o caen en una pared",
           "entonces": "Pedir de nuevo el dato",
           "fundamento": "Sin un inicio y un objetivo válidos no hay problema de búsqueda."},
    "V5": {"si": "El objetivo elegido es distinto de objetivo_heuristica",
           "entonces": "Ambiguo: descartar Greedy y A* y ofrecer cargar otra h(n)",
           "fundamento": "h(n) estima el costo restante hacia un destino concreto; para otro destino no tiene sentido."},
    # Compatibilidad técnica
    "C1": {"si": "La estructura es árbol, grafo o laberinto",
           "entonces": "BFS y DFS son compatibles",
           "fundamento": "Solo necesitan conocer los vecinos de cada nodo (Semana 6, Clases 1 y 2)."},
    "C2": {"si": "La estructura es árbol, grafo o laberinto y los costos son >= 0",
           "entonces": "UCS es compatible (con costo 1 por conexión si no hay costos)",
           "fundamento": "UCS ordena la frontera por g(n) y es óptimo si ningún costo es negativo (Semana 6, Clase 3)."},
    "C3": {"si": "Hay h(n) válida para el objetivo elegido, o es un laberinto de 4 movimientos con costo uniforme",
           "entonces": "Greedy y A* son compatibles (en laberinto con distancia Manhattan)",
           "fundamento": "Ambos necesitan h(n). Manhattan nunca sobreestima con 4 movimientos de igual costo; en grafos generales no se inventa."},
    "C4": {"si": "Es un grafo ponderado y la meta es optimizar",
           "entonces": "Hill Climbing es compatible, con el peso de cada arista como evaluación local f(A,B)",
           "fundamento": "Práctica de Hill Climbing de clase (Semana 5, Clase 3). El peso NO es el costo acumulado g(n)."},
    "C5": {"si": "El archivo es de tipo optimizacion (formato 4.5)",
           "entonces": "El algoritmo genético es compatible (opcional)",
           "fundamento": "Necesita un dominio para codificar individuos y una función objetivo para el fitness."},
    "C6": {"si": "Una técnica no cumple sus requisitos",
           "entonces": "Mostrar 'no ejecutable: falta X' y proponer alternativa o pedir el dato",
           "fundamento": "Manual §5 y §7: informar por qué una técnica no procede."},
    # Pertinencia y contraste
    "E1": {"si": "Meta = pocos pasos, o meta = menor costo con todos los costos iguales",
           "entonces": "Recomendar BFS; contrastar con DFS por orden y expansiones (y con UCS si la meta es menor costo)",
           "fundamento": "BFS explora por niveles (cola FIFO) y encuentra la ruta con menos aristas. Con costos iguales, menos aristas = menor costo, así que UCS debe dar el mismo costo."},
    "E2": {"si": "Meta = menor costo, costos distintos y sin h(n) utilizable",
           "entonces": "Recomendar UCS; contrastar con BFS y DFS para ver el efecto de ignorar los pesos",
           "fundamento": "UCS expande siempre el menor g(n) y garantiza la ruta de menor costo con costos >= 0."},
    "E3": {"si": "Meta = menor costo y h(n) utilizable",
           "entonces": "Recomendar A*; contrastar con UCS (mismo costo, ¿menos expansiones?) y Greedy (¿más rápido pero más caro?)",
           "fundamento": "A* ordena por f(n) = g(n) + h(n); garantiza el óptimo si h(n) nunca sobreestima el costo real."},
    "E4": {"si": "Meta = evaluar heurísticas y h(n) utilizable",
           "entonces": "Recomendar Greedy; contrastar con A* por calidad de ruta y expansiones",
           "fundamento": "Greedy solo mira h(n): suele expandir poco, pero no garantiza la ruta de menor costo."},
    "E5": {"si": "Meta = comparar estrategias de exploración",
           "entonces": "Ejecutar BFS y DFS y comparar su orden de exploración y frontera máxima",
           "fundamento": "Misma búsqueda, distinta frontera: cola FIFO contra pila LIFO."},
    "E6": {"si": "Meta = optimizar sobre un grafo ponderado",
           "entonces": "Recomendar Hill Climbing con laterales y reinicios; contrastar con Hill Climbing simple (misma semilla)",
           "fundamento": "Hill Climbing se detiene en óptimos locales; laterales y reinicios ayudan a escapar, pero no garantizan el óptimo global."},
    "E7": {"si": "Meta = optimizar en un problema de tipo optimizacion",
           "entonces": "Recomendar el algoritmo genético; compararlo con Hill Climbing solo si ambos resuelven el mismo problema",
           "fundamento": "El genético mejora una población con selección, cruza y mutación; no garantiza el óptimo."},
}

# Fichas: lo que se muestra al explicar una recomendación
FICHAS = {
    "BFS": "Cola FIFO. Garantiza la ruta con menos pasos.",
    "DFS": "Pila LIFO. Encuentra una ruta, no necesariamente la más corta.",
    "UCS": "Cola de prioridad por g(n). Garantiza el menor costo con costos >= 0.",
    "Greedy": "Cola de prioridad (h(n), nodo): extrae el menor h(n). Rápido, sin garantía de menor costo.",
    "A*": "Cola de prioridad (f(n), h(n), nodo): menor f(n) = g(n) + h(n); si empata, menor h(n). Óptimo si h(n) no sobreestima.",
    "Hill Climbing": "Búsqueda local por el mejor vecino. Puede quedar en un óptimo local.",
    "Algoritmo genético": "Población con selección, cruza y mutación. Sin garantía de óptimo.",
}


# ----------------------------------------------------------------------------
# Utilidades
# ----------------------------------------------------------------------------
def _es_laberinto(analisis):
    return analisis["hechos"]["estructura"] == "laberinto"


def _es_grafo(analisis):
    return analisis["hechos"]["estructura"] in ("grafo", "arbol")


def _es_optimizacion(analisis):
    return analisis["hechos"]["estructura"] == "optimizacion"


def normalizar_nodo(valor, analisis):
    """
    Convierte lo que llega de la interfaz al tipo de nodo del grafo.
    En laberinto acepta (1, 2), [1, 2] o el texto "1,2" / "(1, 2)" y devuelve la tupla (1, 2).
    """
    if valor is None or not _es_laberinto(analisis):
        return valor
    if isinstance(valor, (list, tuple)) and len(valor) == 2:
        try:
            return (int(valor[0]), int(valor[1]))
        except (TypeError, ValueError):
            return valor
    if isinstance(valor, str):
        partes = valor.replace("(", "").replace(")", "").split(",")
        if len(partes) == 2:
            try:
                return (int(partes[0]), int(partes[1]))
            except ValueError:
                return valor
    return valor


def _etiqueta(nodo):
    return f"({nodo[0]}, {nodo[1]})" if isinstance(nodo, tuple) else str(nodo)


def _pregunta(id_, texto, campo, tipo, opciones=None, etiquetas=None, sugerido=None, ayuda=""):
    return {"id": id_, "texto": texto, "campo": campo, "tipo": tipo,
            "opciones": opciones or [], "etiquetas": etiquetas or [],
            "valor_sugerido": sugerido, "ayuda": ayuda}


def _falta(respuestas, campo):
    return respuestas.get(campo) in (None, "")


def _heuristica_coincide(analisis, objetivo):
    h = analisis["hechos"]
    return h["tiene_heuristica"] and objetivo is not None and h["objetivo_heuristica"] == objetivo


def _metas_posibles(analisis):
    """Solo se ofrecen las metas que el archivo permite."""
    h = analisis["hechos"]
    if _es_optimizacion(analisis):
        return ["optimizar"]
    # "Menor costo" se ofrece siempre: sin costos explícitos UCS usa costo 1 por conexión (manual §4.1)
    metas = ["pocos_pasos", "costo_minimo"]
    metas.append("explorar")
    if h["tiene_heuristica"] or _es_laberinto(analisis):
        metas.append("heuristicas")
    if _es_grafo(analisis) and h["tiene_costos"]:
        metas.append("optimizar")
    return metas


def _meta(analisis, respuestas):
    """En un archivo de optimización la meta es obvia y no se pregunta."""
    return "optimizar" if _es_optimizacion(analisis) else respuestas.get("meta")


# ----------------------------------------------------------------------------
# Módulo 3: preguntas dinámicas
# ----------------------------------------------------------------------------
def preguntas_pendientes(analisis, respuestas=None):
    """
    Devuelve, en orden, las preguntas que todavía faltan según los datos detectados
    y lo que el usuario ya respondió. Lista vacía = ya se puede llamar a inferir().
    Reglas del manual §6: no pedir h(n) si no se evalúa búsqueda heurística, ni
    maximizar/minimizar en una búsqueda de rutas.
    """
    respuestas = respuestas or {}
    if analisis["estado"] == "invalido":
        return []  # primero hay que corregir el archivo

    # P3: dirección ambigua. Va sola porque cambia todos los hechos.
    if analisis["hechos"]["dirigido"] is None and _es_grafo(analisis) and respuestas.get("dirigido") is None:
        grafo = analisis["problema"].get("grafo") or {}
        conexiones = [(n, v) for n, vs in grafo.items() for v in vs]
        sin_regreso = [(n, v) for n, v in conexiones if n not in grafo.get(v, {})]
        if conexiones and len(sin_regreso) == len(conexiones):
            # Ninguna conexión tiene regreso: casi seguro es dirigido; se sugiere, pero decide el usuario
            sugerido = True
            ayuda = (f"Ninguna de las {len(conexiones)} conexiones tiene regreso (por ejemplo {sin_regreso[0][0]}→"
                     f"{sin_regreso[0][1]} existe pero {sin_regreso[0][1]}→{sin_regreso[0][0]} no), y el archivo "
                     "no declara \"dirigido\". Por eso se sugiere: dirigido.")
        else:
            sugerido = None
            ayuda = (f"{len(sin_regreso)} de {len(conexiones)} conexiones no tienen regreso y el archivo no "
                     "indica si es a propósito.")
        return [_pregunta("P3", "¿Las conexiones del grafo son dirigidas (de un solo sentido)?",
                          "dirigido", "si_no", [True, False], ["Sí, dirigidas", "No, van en ambos sentidos"],
                          sugerido=sugerido, ayuda=ayuda)]

    pendientes = []
    meta = _meta(analisis, respuestas)
    if meta is None:
        metas = _metas_posibles(analisis)
        etiquetas = [METAS[m] for m in metas]
        ayuda = ""
        if _es_grafo(analisis) and not analisis["hechos"]["tiene_costos"]:
            # Grafo sin costos (manual §4.1): se usa costo 1 por conexión y se explica para no confundir
            etiquetas[metas.index("costo_minimo")] = "Camino de menor costo (sin costos: cada conexión vale 1)"
            ayuda = ("Tu archivo no trae costos, así que cada conexión vale 1 (manual §4.1). Con eso, el camino de "
                     "menor costo es el mismo que el de pocos pasos: esa opción sirve para comprobar que BFS y UCS "
                     "dan el mismo resultado.")
        pendientes.append(_pregunta("P2", "¿Qué buscas?", "meta", "opciones", metas, etiquetas, ayuda=ayuda))
        return pendientes  # las demás preguntas dependen de la meta

    nodos = analisis["hechos"]["nodos"]
    inicio = normalizar_nodo(respuestas.get("inicio"), analisis)

    if meta in METAS_DE_RUTA or (meta == "optimizar" and _es_grafo(analisis)):
        if meta == "optimizar":
            if _falta(respuestas, "sentido"):
                pendientes.append(_pregunta("H1", "¿Quieres maximizar o minimizar?", "sentido", "opciones",
                                            ["max", "min"], ["Maximizar", "Minimizar"]))
        if _falta(respuestas, "inicio"):
            texto = "¿Cuál es la celda de inicio (fila, columna)?" if _es_laberinto(analisis) else "¿Cuál es el nodo de inicio?"
            pendientes.append(_pregunta("R1", texto, "inicio", "opciones", nodos, [_etiqueta(n) for n in nodos]))
        if _falta(respuestas, "objetivo"):
            opciones = [n for n in nodos if n != inicio]
            texto = "¿Cuál es la celda objetivo (fila, columna)?" if _es_laberinto(analisis) else "¿Cuál es el nodo objetivo?"
            pendientes.append(_pregunta("R1b", texto, "objetivo", "opciones", opciones, [_etiqueta(n) for n in opciones]))

    if meta in METAS_DE_RUTA and _es_laberinto(analisis):
        if _falta(respuestas, "movimientos"):
            pendientes.append(_pregunta("R2", "¿Qué movimientos están permitidos?", "movimientos", "opciones",
                                        [4, 8], ["4 direcciones (arriba, abajo, izquierda, derecha)", "8 direcciones (con diagonales)"],
                                        sugerido=SUGERIDOS["movimientos"]))
        if _falta(respuestas, "costo_movimiento"):
            pendientes.append(_pregunta("R3", "¿Cuánto cuesta cada movimiento?", "costo_movimiento", "numero",
                                        sugerido=SUGERIDOS["costo_movimiento"], ayuda="Costo unitario = 1."))

    # R4: h(n) solo si la meta usa búsqueda heurística y es un grafo
    objetivo = normalizar_nodo(respuestas.get("objetivo"), analisis)
    if (meta in ("costo_minimo", "heuristicas") and _es_grafo(analisis) and objetivo is not None
            and not _heuristica_coincide(analisis, objetivo) and respuestas.get("cargar_heuristica") is None):
        h = analisis["hechos"]
        if h["tiene_heuristica"]:
            texto = (f"La heurística del archivo es para llegar a {h['objetivo_heuristica']}, no a {objetivo}. "
                     "¿Quieres cargar otra h(n)?")
        else:
            texto = f"No hay heurística h(n) para llegar a {objetivo}. ¿Quieres cargarla?"
        pendientes.append(_pregunta("R4", texto, "cargar_heuristica", "si_no", [True, False],
                                    ["Sí, cargar h(n)", "No, usar solo técnicas compatibles"],
                                    ayuda='Formato: {"objetivo_heuristica": "H", "heuristica": {"A": 3, ...}}'))

    if meta == "optimizar" and _es_grafo(analisis):
        for id_, campo, texto in [("H3", "laterales", "¿Cuántos movimientos laterales seguidos permites? (0 = ninguno)"),
                                  ("H4", "reinicios", "¿Cuántos reinicios aleatorios como máximo?"),
                                  ("H5", "iter_max", "¿Cuántas iteraciones como máximo en cada intento?"),
                                  ("H6", "semilla", "Semilla aleatoria (para repetir el mismo resultado)")]:
            if _falta(respuestas, campo):
                pendientes.append(_pregunta(id_, texto, campo, "entero", sugerido=SUGERIDOS[campo]))

    if meta == "optimizar" and _es_optimizacion(analisis):
        if _falta(respuestas, "sentido"):
            pendientes.append(_pregunta("G1", "¿Quieres maximizar o minimizar?", "sentido", "opciones",
                                        ["max", "min"], ["Maximizar", "Minimizar"]))
        for id_, campo, texto, tipo in [("G2", "poblacion", "Tamaño de la población", "entero"),
                                        ("G3", "generaciones", "Número de generaciones", "entero"),
                                        ("G4", "prob_mutacion", "Probabilidad de mutación (0 a 1)", "numero"),
                                        ("G5", "semilla", "Semilla aleatoria", "entero")]:
            if _falta(respuestas, campo):
                pendientes.append(_pregunta(id_, texto, campo, tipo, sugerido=SUGERIDOS[campo]))
    return pendientes


# ----------------------------------------------------------------------------
# Validación de respuestas (regla V4 y parámetros)
# ----------------------------------------------------------------------------
def _validar_nodo(analisis, valor, nombre):
    """Devuelve un mensaje de error o None."""
    if valor is None or valor == "":
        return f"Falta el {nombre}."
    if valor in analisis["problema"]["grafo"]:
        return None
    if _es_laberinto(analisis):
        matriz = analisis["problema"]["laberinto"]
        if not (isinstance(valor, tuple) and len(valor) == 2):
            return f"El {nombre} debe ser una celda (fila, columna); se recibió {valor!r}."
        f, c = valor
        if not (0 <= f < len(matriz) and 0 <= c < len(matriz[0])):
            return f"El {nombre} {_etiqueta(valor)} está fuera del laberinto ({len(matriz)} x {len(matriz[0])})."
        return f"El {nombre} {_etiqueta(valor)} es una pared (1). Elige una celda libre (0)."
    return f"El {nombre} '{valor}' no existe en el grafo."


def _entero(respuestas, campo, minimo, errores, maximo=None):
    valor = respuestas.get(campo, SUGERIDOS.get(campo))
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        errores.append(f"'{campo}' debe ser un número entero; se recibió {valor!r}.")
        return None
    if numero != int(numero) or numero < minimo or (maximo is not None and numero > maximo):
        rango = f"entre {minimo} y {maximo}" if maximo is not None else f"mayor o igual a {minimo}"
        errores.append(f"'{campo}' debe ser un entero {rango}; se recibió {valor!r}.")
        return None
    return int(numero)


def _numero(respuestas, campo, minimo, maximo, errores, incluir_minimo=True):
    valor = respuestas.get(campo, SUGERIDOS.get(campo))
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        errores.append(f"'{campo}' debe ser un número; se recibió {valor!r}.")
        return None
    if numero > maximo or numero < minimo or (not incluir_minimo and numero == minimo):
        errores.append(f"'{campo}' debe estar entre {minimo} y {maximo}; se recibió {valor!r}.")
        return None
    return numero


# ----------------------------------------------------------------------------
# Módulo 4: motor de inferencia
# ----------------------------------------------------------------------------
def _activar(salida, id_regla, detalle=""):
    """Agrega una regla a la lista de reglas activadas (sin repetir)."""
    if any(r["id"] == id_regla for r in salida["reglas_activadas"]):
        return
    regla = dict(BASE_REGLAS[id_regla], id=id_regla)
    if detalle:
        regla["detalle"] = detalle
    salida["reglas_activadas"].append(regla)


def _descartar(salida, algoritmo, motivo, alternativa=""):
    if algoritmo in salida["compatibles"]:
        salida["compatibles"].remove(algoritmo)
    if not any(d["algoritmo"] == algoritmo for d in salida["descartados"]):
        salida["descartados"].append({"algoritmo": algoritmo, "motivo": motivo, "alternativa": alternativa})


def _salida_vacia():
    return {"listo": False, "reglas_activadas": [], "compatibles": [], "descartados": [],
            "pedir_datos": [], "avisos": [], "experimento": None, "entrada": None, "explicacion": ""}


def inferir(analisis, respuestas=None):
    """
    Motor de inferencia. Aplica las reglas en tres capas (validación, compatibilidad,
    pertinencia) y devuelve el plan del experimento. Si falta algo, "listo" es False
    y "pedir_datos" dice qué pedir. Nunca lanza excepciones por datos del usuario.
    """
    respuestas = dict(respuestas or {})
    salida = _salida_vacia()

    # --- Capa 1: validación -------------------------------------------------
    if analisis["estado"] == "invalido":
        _activar(salida, "V1" if analisis["formato"] is None else "V2")
        salida["pedir_datos"] = ["Corrige el archivo: " + e for e in analisis["errores"]]
        return _cerrar(salida)

    if analisis["hechos"]["dirigido"] is None and _es_grafo(analisis):
        if respuestas.get("dirigido") is None:
            _activar(salida, "V3")
            salida["pedir_datos"].append("Indica si el grafo es dirigido (pregunta P3).")
            return _cerrar(salida)
        analisis = aplicar_direccion(analisis, bool(respuestas["dirigido"]))
        _activar(salida, "V3", f"El usuario indicó: {'dirigido' if respuestas['dirigido'] else 'no dirigido'}.")

    meta = _meta(analisis, respuestas)
    if meta not in METAS or meta not in _metas_posibles(analisis):
        salida["pedir_datos"].append("Elige qué buscas (pregunta P2) entre: "
                                     + ", ".join(METAS[m] for m in _metas_posibles(analisis)) + ".")
        return _cerrar(salida)

    hechos = analisis["hechos"]
    errores = []
    inicio = objetivo = None
    usa_nodos = meta in METAS_DE_RUTA or (meta == "optimizar" and _es_grafo(analisis))

    # En laberinto, el grafo se reconstruye con los movimientos y el costo elegidos
    grafo = analisis["problema"]["grafo"]
    movimientos, costo_mov = 4, 1
    if _es_laberinto(analisis):
        movimientos = respuestas.get("movimientos", SUGERIDOS["movimientos"])
        try:
            movimientos = int(movimientos)
        except (TypeError, ValueError):
            movimientos = None
        if movimientos not in (4, 8):
            errores.append(f"Los movimientos permitidos deben ser 4 u 8; se recibió {respuestas.get('movimientos')!r}.")
        costo_mov = _numero(respuestas, "costo_movimiento", 0, 1e9, errores, incluir_minimo=False)
        if not errores:
            grafo = construir_grafo_laberinto(analisis["problema"]["laberinto"], movimientos, costo_mov)

    if usa_nodos:
        inicio = normalizar_nodo(respuestas.get("inicio"), analisis)
        objetivo = normalizar_nodo(respuestas.get("objetivo"), analisis)
        for valor, nombre in ((inicio, "inicio"), (objetivo, "objetivo")):
            error = _validar_nodo(analisis, valor, nombre)
            if error:
                errores.append(error)
        if not errores and inicio == objetivo:
            errores.append("El inicio y el objetivo son el mismo; elige un objetivo distinto.")
    if errores:
        _activar(salida, "V4")
        salida["pedir_datos"].extend(errores)
        return _cerrar(salida)

    # --- Capa 2: compatibilidad técnica ------------------------------------
    salida["compatibles"] = list(ALGORITMOS)
    es_ruta = _es_grafo(analisis) or _es_laberinto(analisis)

    if es_ruta:
        _activar(salida, "C1")
        if hechos["costos_no_negativos"]:
            _activar(salida, "C2")
            if not hechos["tiene_costos"] and not _es_laberinto(analisis):
                salida["avisos"].append("El archivo no trae costos: UCS usará costo 1 por conexión.")
    else:
        for algoritmo in ("BFS", "DFS", "UCS", "Greedy", "A*"):
            _descartar(salida, algoritmo, "Solo aplica a árboles, grafos o laberintos; este archivo es de optimización.")
        _activar(salida, "C6")

    # h(n): laberinto con Manhattan o grafo con heurística para el objetivo elegido
    heuristica = None
    if _es_laberinto(analisis) and usa_nodos:
        if movimientos == 4:
            heuristica = {n: h * costo_mov for n, h in heuristica_manhattan(analisis["problema"]["laberinto"], objetivo).items()}
            _activar(salida, "C3", "Laberinto de 4 movimientos: h(n) = distancia Manhattan × costo por movimiento.")
        else:
            for algoritmo in ("Greedy", "A*"):
                _descartar(salida, algoritmo, "Con 8 movimientos la distancia Manhattan puede sobreestimar el costo (diagonales).",
                           "Usar 4 movimientos o comparar BFS, DFS y UCS.")
            _activar(salida, "C6")
    elif _es_grafo(analisis) and usa_nodos and _heuristica_coincide(analisis, objetivo):
        heuristica = analisis["problema"]["heuristica"]
        _activar(salida, "C3", f"Heurística del archivo hacia {objetivo}.")
        if hechos["heuristica_admisible"] is False:
            salida["avisos"].append("La h(n) sobreestima en algunos nodos: A* puede no dar la ruta de menor costo.")
    elif es_ruta:
        if _es_grafo(analisis) and hechos["tiene_heuristica"] and objetivo is not None:
            _activar(salida, "V5", f"La h(n) es para {hechos['objetivo_heuristica']}, pero el objetivo es {objetivo}.")
            motivo = f"La h(n) del archivo es para {hechos['objetivo_heuristica']}, no para {objetivo}."
        else:
            motivo = "No hay heurística h(n) en el archivo; en grafos no se inventa."
        for algoritmo in ("Greedy", "A*"):
            _descartar(salida, algoritmo, motivo, "Cargar una h(n) para este objetivo o usar UCS para el menor costo.")
        _activar(salida, "C6")

    if _es_grafo(analisis) and hechos["tiene_costos"] and meta == "optimizar":
        _activar(salida, "C4")
    elif _es_grafo(analisis) and hechos["tiene_costos"]:
        _descartar(salida, "Hill Climbing", "La meta elegida es una ruta, no optimizar un valor.",
                   "Elegir 'Optimizar un valor' para usar Hill Climbing con este grafo ponderado.")
    else:
        motivo = ("Este archivo de optimización no es un grafo ponderado; la implementación de clase de Hill Climbing "
                  "usa los pesos de las aristas.") if _es_optimizacion(analisis) else \
                 "Hill Climbing necesita un grafo ponderado: el peso de la arista es la evaluación f(A,B)."
        _descartar(salida, "Hill Climbing", motivo)

    if _es_optimizacion(analisis):
        _activar(salida, "C5")
    else:
        _descartar(salida, "Algoritmo genético", "Solo aplica a un archivo de tipo optimizacion (formato 4.5); es opcional.")

    # --- Capa 3: pertinencia, contraste y diseño del experimento -----------
    heuristica_usable = heuristica is not None
    experimento = None
    if meta == "pocos_pasos" or (meta == "costo_minimo" and not heuristica_usable and hechos["costos_iguales"]):
        detalle = "Todos los costos son iguales: la ruta con menos pasos también es la de menor costo." \
            if meta == "costo_minimo" else ""
        _activar(salida, "E1", detalle)
        if meta == "costo_minimo":
            # Costos iguales (o costo 1 por conexión): UCS entra como contraste para comprobarlo
            experimento = _experimento(1, "E1", "Con costos iguales, ¿BFS obtiene el mismo costo que UCS?",
                                       "BFS y UCS obtendrán el mismo costo total, porque con costos iguales la ruta "
                                       "con menos aristas es la de menor costo; DFS puede dar una ruta más cara.",
                                       "BFS", ["UCS", "DFS"], "costo_total")
        else:
            experimento = _experimento(1, "E1", "¿Qué estrategia encuentra la ruta con menos pasos?",
                                       "BFS encontrará la ruta con menos aristas; DFS puede encontrar una más larga y "
                                       "expandir un número distinto de nodos.",
                                       "BFS", ["DFS"], "longitud")
    elif meta == "costo_minimo" and heuristica_usable:
        _activar(salida, "E3")
        garantia = "garantiza el óptimo porque h(n) no sobreestima" if (_es_laberinto(analisis) and movimientos == 4) or \
            hechos["heuristica_admisible"] else "puede NO ser óptimo porque h(n) sobreestima"
        experimento = _experimento(3, "E3", "¿La heurística reduce las expansiones sin perder la ruta de menor costo?",
                                   f"A* obtendrá el mismo costo que UCS expandiendo menos nodos ({garantia}); Greedy "
                                   "expandirá pocos nodos pero puede dar una ruta más cara.",
                                   "A*", ["UCS", "Greedy"], "costo_total")
    elif meta == "costo_minimo":
        _activar(salida, "E2")
        experimento = _experimento(2, "E2", "¿Qué pasa con el costo si la búsqueda ignora los pesos?",
                                   "UCS obtendrá la ruta de menor costo; BFS puede dar una ruta con menos pasos pero "
                                   "más costo, y DFS una ruta cualquiera.",
                                   "UCS", ["BFS", "DFS"], "costo_total")
    elif meta == "heuristicas":
        if heuristica_usable:
            _activar(salida, "E4")
            experimento = _experimento(3, "E4", "¿Basta con la estimación h(n) para elegir el camino?",
                                       "Greedy expandirá menos nodos que A*, pero su ruta puede costar más; A* dará "
                                       "la ruta de menor costo.",
                                       "Greedy", ["A*"], "costo_total")
        else:
            salida["pedir_datos"].append("Para evaluar heurísticas hace falta una h(n) para este objetivo. "
                                         "Cárgala, o elige 'Camino de menor costo' para comparar UCS con BFS y DFS.")
            return _cerrar(salida)
    elif meta == "explorar":
        _activar(salida, "E5")
        experimento = _experimento(1, "E5", "¿En qué cambia el orden de exploración entre una cola y una pila?",
                                   "BFS recorrerá por niveles y tendrá una frontera más ancha; DFS bajará por una "
                                   "rama y puede llegar al objetivo expandiendo otros nodos.",
                                   "BFS", ["DFS"], "nodos_expandidos")
    elif meta == "optimizar" and _es_grafo(analisis):
        _activar(salida, "E6")
        experimento = _experimento(4, "E6", "¿Los movimientos laterales y los reinicios mejoran a Hill Climbing?",
                                   "Con laterales y reinicios se alcanzará un valor igual o mejor que con Hill Climbing "
                                   "simple, sin garantía de óptimo global.",
                                   "Hill Climbing", [], "mejor_valor", variantes=[
                                       {"nombre": "HC con laterales y reinicios", "algoritmo": "Hill Climbing",
                                        "usa_laterales": True, "usa_reinicios": True},
                                       {"nombre": "HC simple", "algoritmo": "Hill Climbing",
                                        "usa_laterales": False, "usa_reinicios": False}])
    elif meta == "optimizar" and _es_optimizacion(analisis):
        _activar(salida, "E7")
        experimento = _experimento(5, "E7", "¿El algoritmo genético encuentra el mejor valor del paisaje?",
                                   "La población convergerá al mejor valor en pocas generaciones; puede no "
                                   "garantizar el óptimo si la población es pequeña.",
                                   "Algoritmo genético", [], "mejor_valor")

    # Contraste: solo algoritmos compatibles
    no_aptos = [a for a in experimento["contraste"] if a not in salida["compatibles"]]
    for algoritmo in no_aptos:
        experimento["contraste"].remove(algoritmo)
        salida["avisos"].append(f"{algoritmo} no se usa como contraste porque no es compatible.")
    experimento["ejecutar"] = ([experimento["recomendado"]] + experimento["contraste"]
                               if not experimento["variantes"] else [v["nombre"] for v in experimento["variantes"]])

    # Condiciones comunes y parámetros
    params = {}
    if meta == "optimizar" and _es_grafo(analisis):
        params = {"sentido": respuestas.get("sentido"),
                  "laterales": _entero(respuestas, "laterales", 0, errores),
                  "reinicios": _entero(respuestas, "reinicios", 0, errores),
                  "iter_max": _entero(respuestas, "iter_max", 1, errores),
                  "semilla": _entero(respuestas, "semilla", 0, errores)}
    elif meta == "optimizar":
        params = {"sentido": respuestas.get("sentido"),
                  "poblacion": _entero(respuestas, "poblacion", 2, errores),
                  "generaciones": _entero(respuestas, "generaciones", 1, errores),
                  "prob_mutacion": _numero(respuestas, "prob_mutacion", 0, 1, errores),
                  "semilla": _entero(respuestas, "semilla", 0, errores)}
    if meta == "optimizar" and params.get("sentido") not in ("max", "min"):
        errores.append("Indica si quieres maximizar o minimizar (sentido = 'max' o 'min').")
    if errores:
        salida["pedir_datos"].extend(errores)
        return _cerrar(salida)

    salida["entrada"] = {"grafo": grafo if not _es_optimizacion(analisis) else None,
                         "inicio": inicio, "objetivo": objetivo,
                         "heuristica": heuristica,
                         "laberinto": analisis["problema"]["laberinto"],
                         "optimizacion": analisis["problema"]["optimizacion"],
                         "movimientos": movimientos if _es_laberinto(analisis) else None,
                         "costo_movimiento": costo_mov if _es_laberinto(analisis) else None,
                         **params}
    experimento["condiciones"] = _condiciones(analisis, salida["entrada"], meta)
    # Datos para que la conclusión distinga "ruta válida" de "ruta óptima garantizada" (manual §9.3)
    experimento["costos_iguales"] = bool(hechos["costos_iguales"]) if not _es_laberinto(analisis) else True
    experimento["h_admisible"] = (heuristica_usable and ((_es_laberinto(analisis) and movimientos == 4)
                                                         or bool(hechos["heuristica_admisible"])))
    experimento["compatibles_busqueda"] = [a for a in ("BFS", "DFS", "UCS", "Greedy", "A*") if a in salida["compatibles"]]
    salida["experimento"] = experimento
    salida["listo"] = True
    return _cerrar(salida)


def _experimento(id_, regla, pregunta, hipotesis, recomendado, contraste, criterio, variantes=None):
    metricas_ruta = ["exito", "longitud", "costo_total", "nodos_expandidos", "tiempo_ms", "memoria_kb"]
    metricas_opt = ["mejor_valor", "evaluaciones", "iteraciones", "reinicios_usados", "tiempo_ms", "memoria_kb"]
    return {"id": id_, "regla": regla, "pregunta": pregunta, "hipotesis": hipotesis,
            "recomendado": recomendado, "contraste": list(contraste), "variantes": variantes or [],
            "ejecutar": [], "criterio": criterio,
            "metricas": metricas_opt if criterio == "mejor_valor" else metricas_ruta,
            "justificacion": BASE_REGLAS[regla]["fundamento"], "condiciones": ""}


def _condiciones(analisis, entrada, meta):
    partes = ["Mismo archivo para todos los algoritmos"]
    if entrada["inicio"] is not None:
        partes.append(f"inicio {_etiqueta(entrada['inicio'])}, objetivo {_etiqueta(entrada['objetivo'])}")
    if entrada.get("movimientos"):
        partes.append(f"{entrada['movimientos']} movimientos con costo {entrada['costo_movimiento']}")
    if meta == "optimizar":
        partes.append(f"sentido {entrada['sentido']}, semilla {entrada['semilla']}")
        if "laterales" in entrada:
            partes.append(f"laterales {entrada['laterales']}, reinicios {entrada['reinicios']}, "
                          f"máx. {entrada['iter_max']} iteraciones")
    partes.append("vecinos en el orden del archivo")
    return "; ".join(partes) + "."


def _cerrar(salida):
    """Arma el texto del panel de explicación que se muestra antes de ejecutar."""
    lineas = []
    if salida["reglas_activadas"]:
        lineas.append("Reglas activadas: " + ", ".join(r["id"] for r in salida["reglas_activadas"]))
    exp = salida["experimento"]
    if exp:
        lineas.append(f"Experimento {exp['id']}: {exp['pregunta']}")
        lineas.append(f"Recomendado: {exp['recomendado']} ({FICHAS[exp['recomendado']]})")
        if exp["contraste"]:
            lineas.append("Contraste: " + ", ".join(exp["contraste"]))
        if exp["variantes"]:
            lineas.append("Variantes: " + " vs ".join(v["nombre"] for v in exp["variantes"]))
        lineas.append("Hipótesis: " + exp["hipotesis"])
        lineas.append("Por qué: " + exp["justificacion"])
        lineas.append("Condiciones: " + exp["condiciones"])
    for d in salida["descartados"]:
        lineas.append(f"Descartado {d['algoritmo']}: {d['motivo']}")
    for aviso in salida["avisos"]:
        lineas.append("Aviso: " + aviso)
    for dato in salida["pedir_datos"]:
        lineas.append("Falta: " + dato)
    salida["explicacion"] = "\n".join(lineas)
    return salida
