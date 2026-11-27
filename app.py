"""
app.py  -  Interfaz gráfica con Gradio (parte de Luis). Une todos los módulos:

    analisis.py     -> analizar_json, aplicar_direccion, agregar_heuristica   (Shanny)
    motor.py        -> preguntas_pendientes, inferir                           (Shanny)
    busquedas.py    -> ejecutar_busqueda                                       (Leonardo)
    optimizacion.py -> ejecutar_optimizacion                                   (Valeria)
    comparacion.py  -> dibujar, grafica_convergencia, tabla_resumen, comparar  (Valeria)

Flujo de la pantalla (manual §2):
  1. Cargar JSON  ->  2. Datos detectados  ->  3. Objetivo del usuario y parámetros faltantes
  ->  4. Explicación del motor (antes de ejecutar)  ->  5. Una pestaña por algoritmo
  ->  6. Comparación y conclusión automática.  Botón para reiniciar en todo momento.

Uso en Colab:   import app; app.crear_interfaz().launch(share=True)
Uso local:      python app.py
"""

import os
import traceback

import gradio as gr
import matplotlib.pyplot as plt
import pandas as pd

from analisis import analizar_json, aplicar_direccion, agregar_heuristica
from motor import preguntas_pendientes, inferir, METAS
from busquedas import ejecutar_busqueda
from optimizacion import ejecutar_optimizacion
from comparacion import dibujar, grafica_convergencia, tabla_resumen, comparar

CARPETA_EJEMPLOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ejemplos_json")

# Preguntas que van en "Objetivo del usuario"; las demás van en "Parámetros faltantes".
PREGUNTAS_DE_OBJETIVO = ("P3", "P2", "H1", "G1", "R1", "R1b")
N_OBJETIVO = 4      # casillas para preguntas de objetivo (máximo a la vez: H1, R1, R1b)
N_PARAMETROS = 5    # casillas para parámetros (máximo a la vez: H3-H6 o G2-G5)
N_PESTANAS = 4      # pestañas de algoritmo (el experimento más grande corre 3)

ICONO_ESTADO = {"valido": "✅ Válido", "ambiguo": "⚠️ Ambiguo (faltan datos, se puede continuar)",
                "invalido": "❌ Inválido (corrige el archivo)"}


# ============================================================================
# Lógica (sin Gradio): se puede probar desde Python
# ============================================================================
def sesion_vacia():
    """Todo lo que la interfaz recuerda entre clics."""
    return {"original": None, "analisis": None, "respuestas": {}, "preguntas": [],
            "plan": None, "resultados": [], "nombre": ""}


def ejemplos_disponibles():
    if not os.path.isdir(CARPETA_EJEMPLOS):
        return []
    return sorted(f for f in os.listdir(CARPETA_EJEMPLOS) if f.endswith(".json"))


def cargar_contenido(sesion, contenido, nombre):
    """Módulo 1-2: analiza el archivo y reinicia las respuestas."""
    sesion = sesion_vacia()
    analisis = analizar_json(contenido)
    sesion.update(original=analisis, analisis=analisis, nombre=nombre)
    return sesion


def aplicar_respuestas(sesion, nuevas):
    """
    Guarda las respuestas del usuario. P3 (dirigido) cambia los hechos del grafo,
    por eso se aplica sobre el análisis original con aplicar_direccion().
    """
    respuestas = dict(sesion["respuestas"])
    for campo, valor in nuevas.items():
        if valor is not None and valor != "":
            respuestas[campo] = valor
    if "dirigido" in nuevas and nuevas["dirigido"] is not None:
        sesion["analisis"] = aplicar_direccion(sesion["original"], nuevas["dirigido"])
        if sesion.get("heuristica_cargada"):
            sesion["analisis"] = agregar_heuristica(sesion["analisis"], sesion["heuristica_cargada"])
    sesion["respuestas"] = respuestas
    return actualizar(sesion)


def cargar_heuristica_texto(sesion, texto):
    """Pregunta R4: carga una h(n) aparte. Si tiene errores se conserva el análisis anterior."""
    nuevo = agregar_heuristica(sesion["analisis"], texto)
    if nuevo["estado"] == "invalido":
        return sesion, nuevo["errores"]
    sesion["analisis"] = nuevo
    sesion["heuristica_cargada"] = texto
    sesion["respuestas"].pop("cargar_heuristica", None)
    return actualizar(sesion), []


def actualizar(sesion):
    """Recalcula las preguntas pendientes y, si ya no hay, corre el motor de inferencia."""
    analisis = sesion["analisis"]
    sesion["resultados"] = []
    sesion["plan"] = None
    if analisis is None or analisis["estado"] == "invalido":
        sesion["preguntas"] = []
        return sesion
    sesion["preguntas"] = preguntas_pendientes(analisis, sesion["respuestas"])
    if not sesion["preguntas"]:
        sesion["plan"] = inferir(analisis, sesion["respuestas"])
    return sesion


def ejecutar_plan(plan):
    """Corre solo el experimento elegido por las reglas (nunca 'todos los algoritmos')."""
    experimento, entrada = plan["experimento"], plan["entrada"]
    if experimento["variantes"]:
        return [ejecutar_optimizacion(v, entrada) for v in experimento["variantes"]]
    if experimento["recomendado"] == "Algoritmo genético":
        return [ejecutar_optimizacion("Algoritmo genético", entrada)]
    return [ejecutar_busqueda(nombre, entrada) for nombre in experimento["ejecutar"]]


# ---------------------------- Textos para la pantalla -----------------------
def texto_datos(sesion):
    analisis = sesion["analisis"]
    if analisis is None:
        return "Carga un archivo JSON o elige un ejemplo para empezar."
    h = analisis["hechos"]
    lineas = [f"### Archivo: `{sesion['nombre']}`",
              f"**Estado:** {ICONO_ESTADO.get(analisis['estado'], analisis['estado'])}\n",
              f"**Resumen:** {analisis['resumen']}"]
    if analisis["errores"]:
        lineas.append("\n**Qué corregir:**")
        lineas += [f"- {e}" for e in analisis["errores"]]
    if analisis["avisos"]:
        lineas.append("\n**Avisos:**")
        lineas += [f"- {a}" for a in analisis["avisos"]]
    if analisis["estado"] != "invalido":
        filas = [("Estructura", h.get("estructura")), ("Formato", analisis.get("formato")),
                 ("Dirigido", _si_no(h.get("dirigido"))), ("Es árbol", _si_no(h.get("es_arbol"))),
                 ("Conexo", _si_no(h.get("conexo"))), ("Nodos / celdas", h.get("num_nodos")),
                 ("Aristas", h.get("num_aristas")), ("Tiene costos", _si_no(h.get("tiene_costos"))),
                 ("Costos iguales", _si_no(h.get("costos_iguales"))),
                 ("Tiene heurística", _si_no(h.get("tiene_heuristica"))),
                 ("h(n) es para llegar a", h.get("objetivo_heuristica")),
                 ("h(n) admisible", _si_no(h.get("heuristica_admisible")))]
        lineas.append("\n| Dato detectado | Valor |\n|---|---|")
        lineas += [f"| {k} | {v} |" for k, v in filas if v is not None]
    return "\n".join(lineas)


def _si_no(valor):
    return None if valor is None else ("Sí" if valor else "No")


def preguntas_habilitadas(sesion):
    """Las preguntas solo se abren con un archivo válido o ambiguo; un JSON inválido las bloquea."""
    return sesion["analisis"] is not None and sesion["analisis"]["estado"] != "invalido"


def texto_respuestas(sesion):
    if sesion["analisis"] is None:
        return "🔒 Las preguntas aparecerán cuando cargues un archivo JSON. Dependen del tipo de problema que contenga."
    if not preguntas_habilitadas(sesion):
        return ("🔒 **Preguntas bloqueadas: el archivo JSON no es válido.** Corrige lo que se indica en "
                "*2. Datos detectados* y sube un JSON válido (o elige un ejemplo) para continuar.")
    r = sesion["respuestas"]
    if not r:
        return "Responde las preguntas de abajo (dependen del tipo de problema detectado) y pulsa **Confirmar respuestas**."
    nombres = {"meta": "Meta", "dirigido": "Dirigido", "inicio": "Inicio", "objetivo": "Objetivo",
               "sentido": "Sentido", "movimientos": "Movimientos", "costo_movimiento": "Costo por movimiento",
               "cargar_heuristica": "Cargar h(n)", "laterales": "Laterales", "reinicios": "Reinicios",
               "iter_max": "Iteraciones máx.", "semilla": "Semilla", "poblacion": "Población",
               "generaciones": "Generaciones", "prob_mutacion": "Prob. de mutación"}
    partes = []
    for campo, valor in r.items():
        if campo == "meta":
            valor = METAS.get(valor, valor)
        elif isinstance(valor, bool):
            valor = "Sí" if valor else "No"
        partes.append(f"{nombres.get(campo, campo)}: **{valor}**")
    return "Respuestas hasta ahora: " + " · ".join(partes)


def texto_explicacion(plan):
    """Panel del motor: se muestra ANTES de ejecutar (reglas, recomendación, descartes, hipótesis)."""
    if plan is None:
        return "El motor se explicará aquí cuando respondas todas las preguntas."
    lineas = ["### Explicación del motor de inferencia"]
    if plan["reglas_activadas"]:
        lineas.append("| Regla | SI | ENTONCES | Detalle |\n|---|---|---|---|")
        for r in plan["reglas_activadas"]:
            lineas.append(f"| {r['id']} | {r['si']} | {r['entonces']} | {r.get('detalle', '')} |")
    exp = plan["experimento"]
    if exp:
        lineas += [f"\n**Experimento {exp['id']} (regla {exp['regla']}):** {exp['pregunta']}",
                   f"- **Recomendado:** {exp['recomendado']}",
                   f"- **Contraste:** {', '.join(exp['contraste']) if exp['contraste'] else 'ninguno'}"]
        if exp["variantes"]:
            lineas.append(f"- **Variantes:** {' vs '.join(v['nombre'] for v in exp['variantes'])}")
        lineas += [f"- **Se ejecutará:** {', '.join(exp['ejecutar'])}",
                   f"- **Hipótesis:** {exp['hipotesis']}",
                   f"- **Fundamento:** {exp['justificacion']}",
                   f"- **Condiciones:** {exp['condiciones']}"]
    if plan["descartados"]:
        lineas.append("\n**Técnicas descartadas:**")
        for d in plan["descartados"]:
            extra = f" Alternativa: {d['alternativa']}" if d.get("alternativa") else ""
            lineas.append(f"- **{d['algoritmo']}:** {d['motivo']}{extra}")
    if plan["avisos"]:
        lineas.append("\n**Avisos:**")
        lineas += [f"- {a}" for a in plan["avisos"]]
    if plan["pedir_datos"]:
        lineas.append("\n**Falta corregir antes de ejecutar:**")
        lineas += [f"- {d}" for d in plan["pedir_datos"]]
    elif plan["listo"]:
        lineas.append("\n✅ Listo. Pulsa **Ejecutar experimento**.")
    return "\n".join(lineas)


def _txt(nodo):
    return f"({nodo[0]}, {nodo[1]})" if isinstance(nodo, tuple) else str(nodo)


def texto_algoritmo(r):
    """Evidencias 3, 4, 5 y 6 de cada algoritmo: orden, ruta/solución, métricas y terminación."""
    if r.get("ruta"):
        titulo = "Ruta encontrada" if r["exito"] else "Recorrido (no llegó al objetivo)"
        ruta = " → ".join(_txt(n) for n in r["ruta"])
    elif r.get("mejor_estado") is not None:
        titulo = "Mejor solución"
        ruta = f"x = {r['mejor_estado']} (valor {r.get('mejor_valor')})"
    else:
        titulo, ruta = "Resultado", "Sin camino"
    etiqueta_orden = "Orden de búsqueda (nodos expandidos)" if r.get("tipo_orden") == "expandidos" \
        else f"Orden ({r.get('tipo_orden', 'estados visitados')})"
    orden = " → ".join(_txt(n) for n in (r.get("orden") or [])) or "—"
    lineas = [f"### {r['algoritmo']}",
              f"**{titulo}:** {ruta}",
              f"**{etiqueta_orden}:** {orden}",
              f"**Condición de terminación:** {r.get('terminacion')}"]
    if r.get("mensaje") and not r["mensaje"].startswith(("Ruta", "Sin camino", "Mejor solución")):
        lineas.append(f"**Nota:** {r['mensaje']}")
    if r["algoritmo"].startswith("HC") or r["algoritmo"] == "Hill Climbing":
        lineas.append("_En Hill Climbing el peso de la arista se usa como f(A,B), el valor del estado al que "
                      "se llega; no es un costo acumulado g(n)._")
    return "\n\n".join(lineas)


# ============================================================================
# Interfaz Gradio
# ============================================================================
def crear_interfaz():
    with gr.Blocks(title="Sistema experto de búsqueda y optimización") as demo:
        sesion = gr.State(sesion_vacia())
        gr.Markdown("# Sistema experto: búsqueda y optimización\n"
                    "Carga un problema en JSON. El sistema lo analiza, te pregunta lo que falta, "
                    "explica qué reglas aplica y solo después ejecuta el experimento.")

        # ---------------- 1. Cargar ----------------
        with gr.Row():
            archivo = gr.File(label="1. Cargar archivo JSON", file_types=[".json"], type="filepath")
            with gr.Column():
                ejemplo = gr.Dropdown(ejemplos_disponibles(), label="…o elige un ejemplo", value=None)
                boton_reiniciar = gr.Button("🔄 Reiniciar todo", variant="secondary")

        # ---------------- 2. Datos detectados ----------------
        with gr.Accordion("2. Datos detectados", open=True):
            md_datos = gr.Markdown(texto_datos(sesion_vacia()))

        # ---------------- 3. Objetivo y parámetros ----------------
        with gr.Accordion("3. Objetivo del usuario", open=True):
            md_respuestas = gr.Markdown(texto_respuestas(sesion_vacia()))
            slots_obj = [_crear_slot() for _ in range(N_OBJETIVO)]
        with gr.Accordion("Parámetros faltantes", open=True):
            md_parametros = gr.Markdown("")
            slots_par = [_crear_slot() for _ in range(N_PARAMETROS)]
            with gr.Group(visible=False) as grupo_h:
                txt_h = gr.Textbox(label="Pega aquí la heurística h(n)", lines=4,
                                   placeholder='{"objetivo_heuristica": "H", "heuristica": {"A": 6, "B": 7, "H": 0}}')
                boton_h = gr.Button("Cargar h(n)")
        with gr.Row():
            boton_responder = gr.Button("Confirmar respuestas", variant="primary", interactive=False)
            boton_cambiar = gr.Button("Cambiar respuestas (mismo archivo)", interactive=False)
        md_aviso = gr.Markdown("")

        # ---------------- 4. Explicación del motor ----------------
        with gr.Accordion("4. Explicación del motor (antes de ejecutar)", open=True):
            md_explicacion = gr.Markdown(texto_explicacion(None))
            boton_ejecutar = gr.Button("▶ Ejecutar experimento", variant="primary", interactive=False)

        # ---------------- 5 y 6. Resultados ----------------
        gr.Markdown("## 5. Resultados por algoritmo y 6. Comparación")
        with gr.Tabs():
            pestanas = []
            for i in range(N_PESTANAS):
                with gr.Tab(f"Algoritmo {i + 1}", visible=False) as tab:
                    md_alg = gr.Markdown()
                    fig_alg = gr.Plot(label="Gráfica (ruta resaltada o 'Sin camino')")
                    fig_conv = gr.Plot(label="Convergencia", visible=False)
                    metricas = gr.Dataframe(label="Métricas", interactive=False, wrap=True)
                    traza = gr.Dataframe(label="Traza paso a paso", interactive=False, wrap=True)
                pestanas.append((tab, md_alg, fig_alg, fig_conv, metricas, traza))
            with gr.Tab("Comparación", visible=False) as tab_comp:
                tabla_comp = gr.Dataframe(label="Tabla comparativa", interactive=False, wrap=True)
                fig_comp = gr.Plot(label="Métricas")
                fig_comp2 = gr.Plot(label="Convergencia", visible=False)
                md_conclusion = gr.Markdown()

        # ---------------- Conexiones ----------------
        comp_slots = [c for s in slots_obj + slots_par for c in (s["drop"], s["num"])]
        comp_resultados = [c for p in pestanas for c in p] + [tab_comp, tabla_comp, fig_comp, fig_comp2, md_conclusion]
        salidas_pantalla = ([sesion, md_datos, md_respuestas, md_aviso, md_explicacion, boton_ejecutar, grupo_h,
                             boton_responder, boton_cambiar, md_parametros]
                            + comp_slots + comp_resultados)

        def pintar(ses, aviso=""):
            """Devuelve el estado de TODA la pantalla a partir de la sesión."""
            plan = ses["plan"]
            listo = bool(plan and plan["listo"])
            habilitadas = preguntas_habilitadas(ses)
            mostrar_h = habilitadas and ses["respuestas"].get("cargar_heuristica") is True
            valores = [ses, texto_datos(ses), texto_respuestas(ses), aviso, texto_explicacion(plan),
                       gr.Button(interactive=listo), gr.Group(visible=mostrar_h),
                       gr.Button(interactive=habilitadas and bool(ses["preguntas"])),
                       gr.Button(interactive=habilitadas)]
            obj = [p for p in ses["preguntas"] if p["id"] in PREGUNTAS_DE_OBJETIVO]
            par = [p for p in ses["preguntas"] if p["id"] not in PREGUNTAS_DE_OBJETIVO]
            valores.append(texto_parametros(ses, obj, par))
            for slots, preguntas in ((slots_obj, obj), (slots_par, par)):
                for i in range(len(slots)):
                    valores += _pintar_slot(preguntas[i] if i < len(preguntas) else None)
            valores += _pintar_resultados(ses)
            return valores

        def al_cargar_archivo(ses, ruta):
            if not ruta:
                return pintar(ses)
            try:
                with open(ruta, "rb") as f:
                    contenido = f.read()
                ses = actualizar(cargar_contenido(ses, contenido, os.path.basename(ruta)))
                return pintar(ses)
            except Exception as e:  # nunca cerrar la sesión por un error
                return pintar(ses, _error(e))

        def al_elegir_ejemplo(ses, nombre):
            if not nombre:
                return pintar(ses)
            try:
                with open(os.path.join(CARPETA_EJEMPLOS, nombre), "rb") as f:
                    contenido = f.read()
                return pintar(actualizar(cargar_contenido(ses, contenido, nombre)))
            except Exception as e:
                return pintar(ses, _error(e))

        def al_elegir_opcion(ses, *valores):
            """
            Avanza solo al elegir en una lista: si ya están respondidas todas las preguntas
            visibles, las confirma y aparecen las siguientes (por ejemplo, después de P2 salen
            inicio y objetivo). Si falta alguna, no cambia nada para no borrar lo que el usuario eligió.
            """
            if (not preguntas_habilitadas(ses) or not ses["preguntas"]
                    or any(p["tipo"] not in ("opciones", "si_no") for p in ses["preguntas"])):
                # con casillas numéricas visibles se espera a "Confirmar" para que el usuario pueda editarlas
                return [gr.update() for _ in salidas_pantalla]
            preguntas = _ordenar_en_casillas(ses["preguntas"])
            for i, pregunta in enumerate(preguntas):
                if pregunta is not None and _leer_slot(pregunta, valores[2 * i], valores[2 * i + 1]) is None:
                    return [gr.update() for _ in salidas_pantalla]
            return al_responder(ses, *valores)

        def al_responder(ses, *valores):
            if not preguntas_habilitadas(ses):
                return pintar(ses, "Primero sube un JSON válido.")
            try:
                preguntas = _ordenar_en_casillas(ses["preguntas"])
                nuevas, faltan = {}, []
                for i, pregunta in enumerate(preguntas):
                    if pregunta is None:
                        continue
                    valor = _leer_slot(pregunta, valores[2 * i], valores[2 * i + 1])
                    if valor is None:
                        faltan.append(pregunta["texto"])
                    nuevas[pregunta["campo"]] = valor
                ses = aplicar_respuestas(ses, nuevas)
                aviso = ("Falta responder: " + "; ".join(faltan)) if faltan else ""
                return pintar(ses, aviso)
            except Exception as e:
                return pintar(ses, _error(e))

        def al_cargar_h(ses, texto):
            if ses["analisis"] is None:
                return pintar(ses, "Primero carga un archivo.")
            try:
                ses, errores = cargar_heuristica_texto(ses, texto or "")
                aviso = ("**La heurística no se cargó:** " + " ".join(errores)) if errores else "✅ Heurística cargada."
                return pintar(ses, aviso)
            except Exception as e:
                return pintar(ses, _error(e))

        def al_cambiar(ses):
            if ses["original"] is None:
                return pintar(ses)
            ses["analisis"], ses["respuestas"] = ses["original"], {}
            ses.pop("heuristica_cargada", None)
            return pintar(actualizar(ses))

        def al_ejecutar(ses):
            if not (ses["plan"] and ses["plan"]["listo"]):
                return pintar(ses, "Responde todas las preguntas antes de ejecutar.")
            try:
                ses["resultados"] = ejecutar_plan(ses["plan"])
                return pintar(ses, "✅ Experimento ejecutado. Revisa las pestañas de cada algoritmo y la comparación.")
            except Exception as e:
                return pintar(ses, _error(e))

        def al_reiniciar():
            return [gr.File(value=None), gr.Dropdown(value=None)] + pintar(sesion_vacia())

        archivo.upload(al_cargar_archivo, [sesion, archivo], salidas_pantalla)
        ejemplo.input(al_elegir_ejemplo, [sesion, ejemplo], salidas_pantalla)
        boton_responder.click(al_responder, [sesion] + comp_slots, salidas_pantalla)
        for s in slots_obj + slots_par:
            s["drop"].input(al_elegir_opcion, [sesion] + comp_slots, salidas_pantalla)
        boton_h.click(al_cargar_h, [sesion, txt_h], salidas_pantalla)
        boton_cambiar.click(al_cambiar, [sesion], salidas_pantalla)
        boton_ejecutar.click(al_ejecutar, [sesion], salidas_pantalla)
        boton_reiniciar.click(al_reiniciar, None, [archivo, ejemplo] + salidas_pantalla)
    return demo


# ---------------------------- Casillas de pregunta --------------------------
def _ordenar_en_casillas(preguntas):
    """Misma posición que en pantalla: primero las casillas de objetivo, luego las de parámetros."""
    obj = [p for p in preguntas if p["id"] in PREGUNTAS_DE_OBJETIVO]
    par = [p for p in preguntas if p["id"] not in PREGUNTAS_DE_OBJETIVO]
    return obj + [None] * (N_OBJETIVO - len(obj)) + par + [None] * (N_PARAMETROS - len(par))


def texto_parametros(sesion, obj, par):
    if not preguntas_habilitadas(sesion):
        return ""
    if par:
        return "Revisa los valores (los sugeridos ya están escritos) y pulsa **Confirmar respuestas**."
    if obj:
        return ("_Aquí aparecerán los parámetros que falten (movimientos, h(n), laterales, semilla…) "
                "en cuanto respondas lo de arriba. Al elegir las opciones el sistema avanza solo._")
    return "✅ No faltan parámetros." if sesion["plan"] else ""
def _crear_slot():
    """Una casilla de pregunta: lista desplegable (opciones / sí-no) o número."""
    with gr.Row():
        drop = gr.Dropdown(choices=[], visible=False, interactive=True, allow_custom_value=True)
        num = gr.Number(visible=False, interactive=True)
    return {"drop": drop, "num": num}


def _pintar_slot(pregunta):
    if pregunta is None:
        return [gr.Dropdown(visible=False, value=None, choices=[]), gr.Number(visible=False, value=None)]
    etiqueta = f"{pregunta['id']}. {pregunta['texto']}"
    if pregunta["tipo"] in ("opciones", "si_no"):
        etiquetas = pregunta["etiquetas"] or [str(o) for o in pregunta["opciones"]]
        valor = None
        if pregunta.get("valor_sugerido") is not None and pregunta["valor_sugerido"] in pregunta["opciones"]:
            valor = etiquetas[pregunta["opciones"].index(pregunta["valor_sugerido"])]
        return [gr.Dropdown(choices=etiquetas, value=valor, label=etiqueta, info=pregunta.get("ayuda") or None,
                            visible=True), gr.Number(visible=False, value=None)]
    return [gr.Dropdown(visible=False, value=None, choices=[]),
            gr.Number(value=pregunta.get("valor_sugerido"), label=etiqueta,
                      info=pregunta.get("ayuda") or "Valor sugerido ya escrito; puedes cambiarlo.",
                      precision=0 if pregunta["tipo"] == "entero" else None, visible=True)]


def _leer_slot(pregunta, valor_drop, valor_num):
    """Convierte lo elegido en pantalla al valor que espera el motor."""
    if pregunta["tipo"] in ("opciones", "si_no"):
        etiquetas = pregunta["etiquetas"] or [str(o) for o in pregunta["opciones"]]
        if valor_drop not in etiquetas:
            return None
        return pregunta["opciones"][etiquetas.index(valor_drop)]
    if valor_num is None:
        return None
    if pregunta["tipo"] == "entero" or float(valor_num).is_integer():
        return int(valor_num)
    return float(valor_num)


# ---------------------------- Resultados -----------------------------------
def _pintar_resultados(ses):
    resultados, plan = ses["resultados"], ses["plan"]
    plt.close("all")  # libera las figuras de la ejecución anterior
    valores = []
    for i in range(N_PESTANAS):
        if i < len(resultados):
            r = resultados[i]
            convergencia = r.get("historial_valor") is not None and r["algoritmo"] != "Algoritmo genético"
            traza = pd.DataFrame(r.get("pasos") or []).astype(str)
            valores += [gr.Tab(label=r["algoritmo"], visible=True), texto_algoritmo(r),
                        dibujar(r, plan["entrada"]),
                        gr.Plot(value=grafica_convergencia(r) if convergencia else None, visible=convergencia),
                        tabla_resumen(r).astype(str), traza]
        else:
            valores += [gr.Tab(visible=False), "", None, gr.Plot(value=None, visible=False), None, None]
    if resultados:
        comp = comparar(resultados, plan["experimento"])
        texto = "### Conclusión automática\n\n" + comp["conclusion"].replace("\n", "\n\n")
        if comp["advertencias"]:
            texto += "\n\n**Advertencias:**\n" + "\n".join(f"- {a}" for a in comp["advertencias"])
        segunda = comp["figuras"][1] if len(comp["figuras"]) > 1 else None
        valores += [gr.Tab(visible=True), comp["tabla"].reset_index().astype(str), comp["figuras"][0],
                    gr.Plot(value=segunda, visible=segunda is not None), texto]
    else:
        valores += [gr.Tab(visible=False), None, None, gr.Plot(value=None, visible=False), ""]
    return valores


def _error(e):
    traceback.print_exc()
    return f"**Ocurrió un error y se conservó la sesión:** {type(e).__name__}: {e}"


if __name__ == "__main__":
    crear_interfaz().launch()
