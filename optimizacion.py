"""
optimizacion.py  -  Módulo 5, optimización (parte de Valeria).

    hill_climbing(grafo, inicio, objetivo, sentido, laterales, reinicios, iter_max, semilla, nombre)
    algoritmo_genetico(optimizacion, sentido, poblacion, generaciones, prob_mutacion, semilla)   (opcional)
    ejecutar_optimizacion(variante, entrada)  -> llama a lo correcto con plan["entrada"]

HILL CLIMBING SOBRE GRAFO PONDERADO (manual §2 y §4.2)
  El número de cada arista es la evaluación LOCAL del movimiento: f(A,B) = 2 significa
  "moverse de A a B vale 2". No es un costo acumulado g(n).
  - Valor del estado actual = f del movimiento con el que se llegó (al inicio no hay valor).
  - En cada iteración se evalúan los vecinos no visitados y se elige el mejor movimiento
    (mayor f si se maximiza, menor f si se minimiza; en empate, el primero del archivo).
  - Mejora    -> se avanza.
  - Igual     -> movimiento lateral, solo si quedan laterales permitidos.
  - Peor      -> óptimo local: el intento termina.
  - Objetivo  -> como en la clase de reinicio aleatorio (optimo_global), el objetivo es el
                 estado que se quiere alcanzar; al llegar, termina con éxito.
  - Reinicio aleatorio: si un intento termina sin llegar al objetivo, se vuelve a empezar
    desde un nodo al azar todavía no usado como inicio (con semilla para repetirlo).
"""

import math
import random
import time
import tracemalloc


def _txt(nodo):
    return f"({nodo[0]}, {nodo[1]})" if isinstance(nodo, tuple) else str(nodo)


def _num(valor):
    return int(valor) if isinstance(valor, float) and valor.is_integer() else valor


# ----------------------------------------------------------------------------
# Hill Climbing con movimientos laterales y reinicios aleatorios
# ----------------------------------------------------------------------------
def hill_climbing(grafo, inicio, objetivo, sentido="max", laterales=0, reinicios=0,
                  iter_max=100, semilla=7, nombre="Hill Climbing"):
    reloj = time.perf_counter()
    errores = []
    if not isinstance(grafo, dict) or not grafo:
        errores.append("El grafo está vacío.")
    elif inicio not in grafo:
        errores.append(f"El inicio {_txt(inicio)} no existe en el grafo.")
    elif objetivo not in grafo:
        errores.append(f"El objetivo {_txt(objetivo)} no existe en el grafo.")
    if sentido not in ("max", "min"):
        errores.append("sentido debe ser 'max' o 'min'.")
    for nombre_param, valor, minimo in (("laterales", laterales, 0), ("reinicios", reinicios, 0),
                                        ("iter_max", iter_max, 1)):
        if not isinstance(valor, int) or valor < minimo:
            errores.append(f"{nombre_param} debe ser un entero >= {minimo}.")
    if errores:
        return _resultado_hc(nombre, [], [], None, None, 0, 0, 0, [], "error en los datos",
                             reloj, {}, mensaje=" ".join(errores))

    es_mejor = (lambda a, b: a > b) if sentido == "max" else (lambda a, b: a < b)
    elegir = max if sentido == "max" else min
    rng = random.Random(semilla)

    pasos, orden, historial = [], [], []
    evaluaciones = 0
    iteraciones_totales = 0
    reinicios_usados = 0
    inicios_usados = [inicio]
    intentos = []          # (camino, valor_final, llego_al_objetivo, motivo)
    actual_inicio = inicio
    terminacion = ""

    while True:
        # ----- un intento de Hill Climbing -----
        actual = actual_inicio
        camino = [actual]
        visitados = {actual}
        valor_actual = None
        laterales_seguidos = 0
        orden.append(actual)
        motivo = None
        for _ in range(iter_max):
            if actual == objetivo:
                motivo = "objetivo alcanzado"
                break
            candidatos = [(v, f) for v, f in grafo[actual].items() if v not in visitados]
            evaluaciones += len(candidatos)
            iteraciones_totales += 1
            texto_vecinos = ", ".join(f"{_txt(v)}: f={_num(f)}" for v, f in candidatos) or "ninguno sin visitar"
            if not candidatos:
                motivo = "sin vecinos sin visitar"
                pasos.append(_fila(pasos, reinicios_usados + 1, actual, valor_actual, texto_vecinos, "—",
                                   "Se detiene: no hay vecinos sin visitar", laterales_seguidos, intentos, valor_actual, es_mejor))
                break
            mejor_vecino, mejor_f = elegir(candidatos, key=lambda par: par[1])
            if valor_actual is None or es_mejor(mejor_f, valor_actual):
                tipo = "Mejora"
                laterales_seguidos = 0
            elif mejor_f == valor_actual and laterales_seguidos < laterales:
                tipo = "Movimiento lateral"
                laterales_seguidos += 1
            else:
                motivo = "límite de laterales agotado" if mejor_f == valor_actual else "óptimo local"
                comparacion = "=" if mejor_f == valor_actual else ("<" if sentido == "max" else ">")
                pasos.append(_fila(pasos, reinicios_usados + 1, actual, valor_actual, texto_vecinos,
                                   f"{_txt(actual)}→{_txt(mejor_vecino)} (f={_num(mejor_f)}) no se toma",
                                   f"Se detiene: {motivo} ({_num(mejor_f)} {comparacion} {_num(valor_actual)})",
                                   laterales_seguidos, intentos, valor_actual, es_mejor))
                break
            pasos.append(_fila(pasos, reinicios_usados + 1, actual, valor_actual, texto_vecinos,
                               f"{_txt(actual)}→{_txt(mejor_vecino)} (f={_num(mejor_f)})", tipo,
                               laterales_seguidos, intentos, mejor_f, es_mejor))
            actual, valor_actual = mejor_vecino, mejor_f
            camino.append(actual)
            visitados.add(actual)
            orden.append(actual)
            historial.append(_num(valor_actual))
        else:
            motivo = "objetivo alcanzado" if actual == objetivo else "límite de iteraciones"
        if actual == objetivo:
            motivo = "objetivo alcanzado"
        intentos.append((camino, valor_actual, motivo == "objetivo alcanzado", motivo))

        if motivo == "objetivo alcanzado":
            pasos.append(_fila(pasos, reinicios_usados + 1, actual, valor_actual, "—", "—",
                               "Objetivo alcanzado", laterales_seguidos, intentos, valor_actual, es_mejor))
            terminacion = "objetivo alcanzado"
            break
        # ----- ¿reinicio aleatorio? -----
        disponibles = [n for n in grafo if n not in inicios_usados and n != objetivo]  # empezar en el objetivo sería trampa
        if reinicios_usados >= reinicios or not disponibles:
            terminacion = motivo if reinicios == 0 else (
                "reinicios agotados" if reinicios_usados >= reinicios else "no quedan nodos para reiniciar")
            break
        actual_inicio = rng.choice(disponibles)
        inicios_usados.append(actual_inicio)
        reinicios_usados += 1
        pasos.append(_fila(pasos, reinicios_usados + 1, actual_inicio, None, "—", "—",
                           f"Reinicio aleatorio #{reinicios_usados} desde {_txt(actual_inicio)}",
                           0, intentos, None, es_mejor))

    # Mejor intento: primero los que llegaron al objetivo; luego el de mejor valor
    def clave(intento):
        _, valor, llego, _ = intento
        if valor is None:
            valor = -math.inf if sentido == "max" else math.inf
        return (llego, valor if sentido == "max" else -valor)
    mejor = max(intentos, key=clave)
    intento_mejor = intentos.index(mejor) + 1   # 1 = desde el inicio elegido; > 1 = tras un reinicio
    config = {"inicio": inicio, "objetivo": objetivo, "sentido": sentido, "laterales": laterales,
              "reinicios": reinicios, "iter_max": iter_max, "semilla": semilla}
    resultado = _resultado_hc(nombre, mejor[0], orden, mejor[1], mejor[2], evaluaciones, iteraciones_totales,
                              reinicios_usados, historial, terminacion, reloj, config, pasos=pasos)
    resultado["intento_mejor"] = intento_mejor
    if intento_mejor > 1 and mejor[0]:
        resultado["mensaje"] = resultado["mensaje"].replace(
            "Mejor recorrido: ", f"Mejor recorrido (intento {intento_mejor}, tras reinicio desde {_txt(mejor[0][0])}): ", 1)
    return resultado


def _mejor_conocido(intentos, valor_nuevo, es_mejor):
    valores = [v for _, v, _, _ in intentos if v is not None]
    if valor_nuevo is not None:
        valores.append(valor_nuevo)
    if not valores:
        return "—"
    mejor = valores[0]
    for v in valores[1:]:
        if es_mejor(v, mejor):
            mejor = v
    return _num(mejor)


def _fila(pasos, intento, estado, valor, vecinos, movimiento, tipo, laterales_usados, intentos, valor_nuevo, es_mejor):
    return {"Paso": len(pasos) + 1, "Intento": intento, "Estado": _txt(estado),
            "Valor del estado": "—" if valor is None else _num(valor),
            "Vecinos evaluados": vecinos, "Movimiento elegido": movimiento,
            "Mejora / lateral / reinicio": tipo, "Laterales usados": laterales_usados,
            "Mejor valor conocido": _mejor_conocido(intentos, valor_nuevo, es_mejor)}


def _resultado_hc(nombre, ruta, orden, valor, llego, evaluaciones, iteraciones, reinicios_usados,
                  historial, terminacion, reloj, config, pasos=None, mensaje=None):
    exito = bool(llego)
    if mensaje is None:
        estado_final = _txt(ruta[-1]) if ruta else "—"
        mensaje = (("Llegó al objetivo. " if exito else "No llegó al objetivo. ")
                   + "Mejor recorrido: " + " → ".join(_txt(n) for n in ruta)
                   + f" (estado final {estado_final}, valor {_num(valor) if valor is not None else '—'})")
    return {
        "algoritmo": nombre, "exito": exito, "ruta": ruta or None,
        "costo_total": None,                # en HC el peso NO es costo acumulado
        "longitud": len(ruta) - 1 if ruta else None,
        "orden": orden, "tipo_orden": "estados visitados",
        "nodos_expandidos": iteraciones,
        "mejor_estado": ruta[-1] if ruta else None,
        "mejor_valor": _num(valor) if valor is not None else None,
        "evaluaciones": evaluaciones, "iteraciones": iteraciones,
        "reinicios_usados": reinicios_usados, "historial_valor": historial,
        "pasos": pasos or [], "terminacion": terminacion, "mensaje": mensaje,
        "tiempo_ms": round((time.perf_counter() - reloj) * 1000, 3), "config": config,
    }


# ----------------------------------------------------------------------------
# Algoritmo genético sobre el paisaje discreto del formato 4.5 (OPCIONAL)
# Nota: la clase de algoritmo genético (Semana 9) no está en los archivos del
# proyecto; esto sigue el temario: población, cromosoma, fitness, selección,
# cruza, mutación y generaciones.
# ----------------------------------------------------------------------------
def algoritmo_genetico(optimizacion, sentido="max", poblacion=20, generaciones=30,
                       prob_mutacion=0.1, semilla=7, prob_cruza=0.8):
    reloj = time.perf_counter()
    dominio = optimizacion["dominio"]
    valores = optimizacion["valores_objetivo"]
    n = len(valores)
    bits = max(1, math.ceil(math.log2(n)))          # cromosoma binario del índice
    rng = random.Random(semilla)

    def decodificar(cromosoma):
        return int("".join(map(str, cromosoma)), 2)

    def x_de(indice):
        return _num(dominio["min"] + indice * dominio["paso"])

    def aptitud(cromosoma):
        """Restricción: un índice fuera del dominio no es válido y recibe la peor aptitud."""
        indice = decodificar(cromosoma)
        if indice >= n:
            return -math.inf
        return valores[indice] if sentido == "max" else -valores[indice]

    evaluaciones = 0
    individuos = [[rng.randint(0, 1) for _ in range(bits)] for _ in range(poblacion)]
    pasos, historial, orden = [], [], []
    mejor_global, mejor_aptitud = None, -math.inf
    terminacion = f"se completaron las {generaciones} generaciones"

    for generacion in range(generaciones + 1):
        aptitudes = [aptitud(c) for c in individuos]
        evaluaciones += len(individuos)
        validas = [a for a in aptitudes if a != -math.inf]
        i_mejor = max(range(len(individuos)), key=lambda i: aptitudes[i])
        if aptitudes[i_mejor] > mejor_aptitud:
            mejor_aptitud, mejor_global = aptitudes[i_mejor], list(individuos[i_mejor])
        valor_mejor = valores[decodificar(mejor_global)]
        promedio = sum(a if sentido == "max" else -a for a in validas) / len(validas) if validas else None
        orden.append(x_de(decodificar(individuos[i_mejor])) if aptitudes[i_mejor] != -math.inf else None)
        historial.append(_num(valor_mejor))
        pasos.append({"Generación": generacion,
                      "Mejor individuo": f"{''.join(map(str, mejor_global))} → x={x_de(decodificar(mejor_global))}",
                      "Mejor fitness": _num(valor_mejor),
                      "Fitness promedio": round(promedio, 3) if promedio is not None else "—",
                      "Tamaño de población": len(individuos),
                      "Inválidos (fuera del dominio)": len(individuos) - len(validas),
                      "Evaluaciones acumuladas": evaluaciones})
        if generacion == generaciones:
            break
        if len({tuple(c) for c in individuos}) == 1:
            terminacion = f"convergencia en la generación {generacion}: todos los individuos son iguales"
            break
        # Elitismo: el mejor pasa directo
        nueva = [list(mejor_global)]
        while len(nueva) < poblacion:
            padre1 = _torneo(individuos, aptitudes, rng)
            padre2 = _torneo(individuos, aptitudes, rng)
            if rng.random() < prob_cruza and bits > 1:
                corte = rng.randint(1, bits - 1)          # cruza de un punto
                hijo = padre1[:corte] + padre2[corte:]
            else:
                hijo = list(padre1)
            hijo = [1 - b if rng.random() < prob_mutacion else b for b in hijo]  # mutación por bit
            nueva.append(hijo)
        individuos = nueva

    indice = decodificar(mejor_global)
    config = {"sentido": sentido, "poblacion": poblacion, "generaciones": generaciones,
              "prob_mutacion": prob_mutacion, "prob_cruza": prob_cruza, "semilla": semilla,
              "codificacion": f"binaria de {bits} bits (índice del dominio)"}
    return {
        "algoritmo": "Algoritmo genético", "exito": True, "ruta": None, "costo_total": None,
        "longitud": None, "orden": orden, "tipo_orden": "mejor solución de cada generación",
        "nodos_expandidos": evaluaciones,
        "mejor_estado": x_de(indice), "mejor_valor": _num(valores[indice]),
        "evaluaciones": evaluaciones, "iteraciones": len(pasos) - 1, "generaciones": len(pasos) - 1,
        "reinicios_usados": 0, "historial_valor": historial, "pasos": pasos,
        "terminacion": terminacion,
        "mensaje": f"Mejor solución x={x_de(indice)} con valor {_num(valores[indice])}",
        "tiempo_ms": round((time.perf_counter() - reloj) * 1000, 3), "config": config,
    }


def _torneo(individuos, aptitudes, rng, tamano=2):
    """Selección por torneo: gana el de mayor aptitud entre 2 elegidos al azar."""
    elegidos = rng.sample(range(len(individuos)), min(tamano, len(individuos)))
    return list(individuos[max(elegidos, key=lambda i: aptitudes[i])])


def ejecutar_optimizacion(variante, entrada):
    """
    variante: un elemento de plan["experimento"]["variantes"] (Hill Climbing)
              o el texto "Algoritmo genético".
    También mide la memoria máxima (KB) con tracemalloc en una segunda ejecución con la misma semilla.
    """
    if variante == "Algoritmo genético" or (isinstance(variante, dict) and variante.get("algoritmo") == "Algoritmo genético"):
        funcion = algoritmo_genetico
        argumentos = (entrada["optimizacion"], entrada["sentido"], entrada["poblacion"],
                      entrada["generaciones"], entrada["prob_mutacion"], entrada["semilla"])
        opciones = {}
    else:
        funcion = hill_climbing
        argumentos = (entrada["grafo"], entrada["inicio"], entrada["objetivo"], entrada["sentido"],
                      entrada["laterales"] if variante["usa_laterales"] else 0,
                      entrada["reinicios"] if variante["usa_reinicios"] else 0,
                      entrada["iter_max"], entrada["semilla"])
        opciones = {"nombre": variante["nombre"]}
    resultado = funcion(*argumentos, **opciones)
    resultado["memoria_kb"] = _medir_memoria_kb(lambda: funcion(*argumentos, **opciones))
    return resultado


def _medir_memoria_kb(ejecutar):
    """Memoria máxima (KB) de una ejecución, medida aparte para no inflar el tiempo reportado."""
    if tracemalloc.is_tracing():
        return None
    tracemalloc.start()
    try:
        ejecutar()
        _, pico = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    return round(pico / 1024, 1)
