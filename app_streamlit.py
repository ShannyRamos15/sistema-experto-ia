"""
app_streamlit.py  -  Interfaz web con Streamlit (reemplaza a app.py de Gradio, que se conserva de respaldo).

Usa los mismos módulos del equipo SIN cambiarlos:
    analisis.py     -> analizar_json, aplicar_direccion, agregar_heuristica   (Shanny)
    motor.py        -> preguntas_pendientes, inferir, METAS                    (Shanny)
    busquedas.py    -> ejecutar_busqueda                                       (Leonardo)
    optimizacion.py -> ejecutar_optimizacion                                   (Valeria)
    comparacion.py  -> dibujar, grafica_convergencia, tabla_resumen, comparar  (Valeria)

Flujo de la pantalla (igual que app.py):
  1. Cargar JSON  ->  2. Datos detectados (válido / ambiguo / inválido)
  ->  3. Preguntas dinámicas, UNA A UNA (bloqueadas si el JSON es inválido)
  ->  4. Explicación del motor (antes de ejecutar)  ->  5. Una pestaña por algoritmo
  ->  6. Comparación y conclusión automática.  Botón para reiniciar en todo momento.

Correr localmente:   streamlit run app_streamlit.py
"""

import os

import matplotlib
matplotlib.use("Agg")  # dibujar sin ventana (necesario en servidor)
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from analisis import analizar_json, aplicar_direccion, agregar_heuristica
from motor import preguntas_pendientes, inferir, METAS
from busquedas import ejecutar_busqueda
from optimizacion import ejecutar_optimizacion
from comparacion import dibujar, grafica_convergencia, tabla_resumen, comparar

CARPETA_EJEMPLOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ejemplos_json")

ESTADOS = {
    "valido": ("Válido", "El archivo se puede usar tal como está.", "ok"),
    "ambiguo": ("Ambiguo", "Faltan datos, pero se puede continuar respondiendo las preguntas.", "warn"),
    "invalido": ("Inválido", "Corrige el archivo para continuar.", "err"),
}

NOMBRES_CAMPOS = {"meta": "Meta", "dirigido": "Dirigido", "inicio": "Inicio", "objetivo": "Objetivo",
                  "sentido": "Sentido", "movimientos": "Movimientos", "costo_movimiento": "Costo por movimiento",
                  "cargar_heuristica": "Cargar h(n)", "laterales": "Laterales", "reinicios": "Reinicios",
                  "iter_max": "Iteraciones máx.", "semilla": "Semilla", "poblacion": "Población",
                  "generaciones": "Generaciones", "prob_mutacion": "Prob. de mutación"}


# ============================================================================
# Lógica de la sesión (sin Streamlit): la misma de app.py
# ============================================================================
def sesion_vacia():
    """Todo lo que la página recuerda entre clics."""
    return {"original": None, "analisis": None, "respuestas": {}, "preguntas": [],
            "plan": None, "resultados": [], "nombre": "", "heuristica_cargada": None}


def ejemplos_disponibles():
    if not os.path.isdir(CARPETA_EJEMPLOS):
        return []
    return sorted(f for f in os.listdir(CARPETA_EJEMPLOS) if f.endswith(".json"))


def cargar_contenido(contenido, nombre):
    """Módulos 1-2: analiza el archivo y empieza una sesión nueva."""
    sesion = sesion_vacia()
    analisis = analizar_json(contenido)
    sesion.update(original=analisis, analisis=analisis, nombre=nombre)
    return actualizar(sesion)


def aplicar_respuestas(sesion, nuevas):
    """
    Guarda respuestas. P3 (dirigido) cambia los hechos del grafo, por eso se aplica
    sobre el análisis ORIGINAL con aplicar_direccion().
    """
    for campo, valor in nuevas.items():
        if valor is not None and valor != "":
            sesion["respuestas"][campo] = valor
    if nuevas.get("dirigido") is not None:
        sesion["analisis"] = aplicar_direccion(sesion["original"], nuevas["dirigido"])
        if sesion["heuristica_cargada"]:
            sesion["analisis"] = agregar_heuristica(sesion["analisis"], sesion["heuristica_cargada"])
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


def deshacer_ultima(sesion):
    """Quita la última respuesta y vuelve a aplicar las demás desde el análisis original."""
    anteriores = list(sesion["respuestas"].items())[:-1]
    heuristica = sesion["heuristica_cargada"]
    nueva = sesion_vacia()
    nueva.update(original=sesion["original"], analisis=sesion["original"], nombre=sesion["nombre"])
    if heuristica:
        nueva, _ = cargar_heuristica_texto(nueva, heuristica)
    for campo, valor in anteriores:
        nueva = aplicar_respuestas(nueva, {campo: valor})
    return actualizar(nueva)


def actualizar(sesion):
    """Recalcula las preguntas pendientes y, si ya no hay, corre el motor de inferencia."""
    analisis = sesion["analisis"]
    sesion["resultados"], sesion["plan"] = [], None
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


def _txt(nodo):
    return f"({nodo[0]}, {nodo[1]})" if isinstance(nodo, tuple) else str(nodo)


def _si_no(valor):
    return None if valor is None else ("Sí" if valor else "No")


def _valor_legible(campo, valor):
    if campo == "meta":
        return METAS.get(valor, valor)
    if isinstance(valor, bool):
        return "Sí" if valor else "No"
    return _txt(valor)


# ============================================================================
# Estilo
# ============================================================================
CSS = """
<style>
.block-container {padding-top: 2rem; max-width: 1100px;}
.hero {background: linear-gradient(120deg, #4338ca 0%, #7c3aed 55%, #db2777 100%);
       color: #fff; border-radius: 18px; padding: 26px 30px; margin-bottom: 18px;}
.hero h1 {color: #fff; font-size: 1.9rem; margin: 0 0 6px 0; padding: 0;}
.hero p {color: #ede9fe; margin: 0; font-size: 1rem;}
.pasos {display: flex; gap: 6px; flex-wrap: wrap; margin: 4px 0 22px 0;}
.paso {flex: 1 1 120px; text-align: center; padding: 8px 6px; border-radius: 10px; font-size: .82rem;
       background: rgba(127,127,127,.10); color: inherit; opacity: .55; border: 1px solid transparent;}
.paso.hecho {opacity: 1; background: rgba(16,185,129,.14); border-color: rgba(16,185,129,.35);}
.paso.actual {opacity: 1; background: rgba(124,58,237,.16); border-color: rgba(124,58,237,.55); font-weight: 600;}
.paso.bloq {opacity: 1; background: rgba(239,68,68,.12); border-color: rgba(239,68,68,.4);}
.estado {border-radius: 14px; padding: 14px 18px; margin: 6px 0 14px 0; border: 1px solid;}
.estado b {font-size: 1.05rem;}
.estado.ok {background: rgba(16,185,129,.10); border-color: rgba(16,185,129,.45);}
.estado.warn {background: rgba(245,158,11,.10); border-color: rgba(245,158,11,.5);}
.estado.err {background: rgba(239,68,68,.10); border-color: rgba(239,68,68,.5);}
.chips {display: flex; flex-wrap: wrap; gap: 6px; margin: 4px 0 10px 0;}
.chip {background: rgba(124,58,237,.12); border: 1px solid rgba(124,58,237,.35); border-radius: 999px;
       padding: 3px 11px; font-size: .84rem;}
.tarjeta {border: 1px solid rgba(127,127,127,.25); border-radius: 14px; padding: 16px 18px; margin-bottom: 10px;}
.etiqueta {font-size: .75rem; text-transform: uppercase; letter-spacing: .06em; opacity: .65;}
h3.seccion {margin-top: 1.4rem; margin-bottom: .4rem;}
</style>
"""


def seccion(numero, titulo):
    st.markdown(f"<h3 class='seccion'>{numero}. {titulo}</h3>", unsafe_allow_html=True)


def barra_pasos(ses):
    """Indicador de avance: en qué paso del flujo va el usuario."""
    a = ses["analisis"]
    invalido = a is not None and a["estado"] == "invalido"
    estados = []
    estados.append("hecho" if a else "actual")                              # 1 cargar
    estados.append("bloq" if invalido else ("hecho" if a else ""))          # 2 datos
    if a is None or invalido:
        estados.append("bloq" if invalido else "")
    else:
        estados.append("actual" if ses["preguntas"] else "hecho")           # 3 preguntas
    plan = ses["plan"]
    estados.append("hecho" if ses["resultados"] else ("actual" if plan else ""))  # 4 motor
    estados.append("hecho" if ses["resultados"] else "")                    # 5 resultados
    estados.append("hecho" if ses["resultados"] else "")                    # 6 comparación
    nombres = ["1 · Cargar JSON", "2 · Datos detectados", "3 · Preguntas", "4 · Motor de inferencia",
               "5 · Resultados", "6 · Comparación"]
    html = "".join(f"<div class='paso {e}'>{n}</div>" for n, e in zip(nombres, estados))
    st.markdown(f"<div class='pasos'>{html}</div>", unsafe_allow_html=True)


# ============================================================================
# Secciones de la página
# ============================================================================
def panel_carga():
    """Barra lateral: subir archivo, elegir ejemplo o reiniciar."""
    with st.sidebar:
        st.markdown("## 1. Cargar problema")
        archivo = st.file_uploader("Sube un archivo JSON", type=["json"], key=f"subida_{st.session_state.version}")
        if archivo is not None and st.session_state.ultimo_archivo != (archivo.name, archivo.size):
            st.session_state.ultimo_archivo = (archivo.name, archivo.size)
            st.session_state.ses = cargar_contenido(archivo.getvalue(), archivo.name)
            st.session_state.aviso = None
        st.markdown("<div style='text-align:center;opacity:.6;margin:6px 0'>o bien</div>", unsafe_allow_html=True)
        ejemplos = ejemplos_disponibles()
        elegido = st.selectbox("Elige un ejemplo", ["—"] + ejemplos, key=f"ejemplo_{st.session_state.version}")
        if st.button("Cargar ejemplo", width="stretch", disabled=elegido == "—"):
            with open(os.path.join(CARPETA_EJEMPLOS, elegido), "rb") as f:
                st.session_state.ses = cargar_contenido(f.read(), elegido)
            st.session_state.aviso = None
            st.rerun()
        st.divider()
        if st.button("🔄 Reiniciar todo", width="stretch"):
            st.session_state.ses = sesion_vacia()
            st.session_state.version += 1  # limpia el cargador de archivos y la lista de ejemplos
            st.session_state.ultimo_archivo = None
            st.session_state.aviso = None
            st.rerun()
        st.caption("Proyecto integrador · Fundamentos de IA\n\nLeonardo Díaz · Valeria Lagunas · "
                   "Luis Hernández · Shanny Ramos")


def panel_datos(ses):
    seccion(2, "Datos detectados")
    a = ses["analisis"]
    titulo, explicacion, clase = ESTADOS.get(a["estado"], (a["estado"], "", "warn"))
    icono = {"ok": "✅", "warn": "⚠️", "err": "❌"}[clase]
    st.markdown(f"<div class='estado {clase}'><span class='etiqueta'>Archivo · {ses['nombre']}</span><br>"
                f"{icono} <b>{titulo}</b> — {explicacion}<br><span style='opacity:.85'>{a['resumen']}</span></div>",
                unsafe_allow_html=True)
    if a["errores"]:
        st.error("**Qué corregir:**\n\n" + "\n".join(f"- {e}" for e in a["errores"]))
    if a["avisos"]:
        st.warning("**Avisos:**\n\n" + "\n".join(f"- {x}" for x in a["avisos"]))
    if a["estado"] == "invalido":
        return
    h = a["hechos"]
    filas = [("Estructura", h.get("estructura")), ("Formato", a.get("formato")),
             ("Dirigido", _si_no(h.get("dirigido"))), ("Es árbol", _si_no(h.get("es_arbol"))),
             ("Conexo", _si_no(h.get("conexo"))), ("Nodos / celdas", h.get("num_nodos")),
             ("Aristas", h.get("num_aristas")), ("Tiene costos", _si_no(h.get("tiene_costos"))),
             ("Costos iguales", _si_no(h.get("costos_iguales"))),
             ("Tiene heurística", _si_no(h.get("tiene_heuristica"))),
             ("h(n) es para llegar a", h.get("objetivo_heuristica")),
             ("h(n) admisible", _si_no(h.get("heuristica_admisible")))]
    filas = [(k, str(v)) for k, v in filas if v is not None]
    with st.expander("Ver todos los datos detectados", expanded=False):
        st.dataframe(pd.DataFrame(filas, columns=["Dato detectado", "Valor"]), hide_index=True,
                     width="stretch")
    cols = st.columns(4)
    resumen = [("Estructura", h.get("estructura")), ("Nodos / celdas", h.get("num_nodos")),
               ("Aristas", h.get("num_aristas")), ("Costos", _si_no(h.get("tiene_costos")))]
    for col, (k, v) in zip(cols, resumen):
        col.metric(k, "—" if v is None else str(v))


def panel_preguntas(ses):
    seccion(3, "Preguntas")
    a = ses["analisis"]
    if a["estado"] == "invalido":
        st.markdown("<div class='estado err'>🔒 <b>Preguntas bloqueadas: el archivo JSON no es válido.</b><br>"
                    "Corrige lo que se indica arriba y sube un JSON válido (o elige un ejemplo) para continuar."
                    "</div>", unsafe_allow_html=True)
        return

    r = ses["respuestas"]
    if r:
        chips = "".join(f"<span class='chip'>{NOMBRES_CAMPOS.get(c, c)}: <b>{_valor_legible(c, v)}</b></span>"
                        for c, v in r.items())
        st.markdown(f"<div class='etiqueta'>Respuestas hasta ahora</div><div class='chips'>{chips}</div>",
                    unsafe_allow_html=True)

    if st.session_state.aviso:
        tipo, texto = st.session_state.aviso
        (st.success if tipo == "ok" else st.error)(texto)
        st.session_state.aviso = None

    # Pregunta R4 contestada con "Sí": pedir la heurística antes de seguir
    if r.get("cargar_heuristica") is True:
        caja_heuristica(ses)
        return

    if not ses["preguntas"]:
        c1, c2 = st.columns(2)
        if r and c1.button("↩️ Deshacer última respuesta", width="stretch"):
            st.session_state.ses = deshacer_ultima(ses)
            st.rerun()
        if r and c2.button("Cambiar todas las respuestas", width="stretch"):
            st.session_state.ses = cargar_contenido_desde_original(ses)
            st.rerun()
        if not r:
            st.info("No hace falta preguntar nada: el archivo ya tiene todo lo necesario.")
        return

    # Una pregunta a la vez: la primera pendiente según el motor
    p = ses["preguntas"][0]
    numero = len(r) + 1
    with st.container(border=True):
        st.markdown(f"<span class='etiqueta'>Pregunta {numero} · {p['id']}</span>", unsafe_allow_html=True)
        st.markdown(f"#### {p['texto']}")
        if p.get("ayuda"):
            st.caption(p["ayuda"])
        valor = widget_pregunta(p, clave=f"preg_{p['id']}_{numero}_{st.session_state.version}")
        c1, c2, c3 = st.columns([1.3, 1.3, 1])
        siguiente = c1.button("Siguiente ➜", type="primary", width="stretch")
        numericas = [q for q in ses["preguntas"] if q["tipo"] in ("entero", "numero")]
        usar_sugeridos = False
        if p["tipo"] in ("entero", "numero") and len(numericas) > 1:
            usar_sugeridos = c2.button("Usar sugeridos en el resto", width="stretch",
                                       help="Acepta este valor y los valores sugeridos de los parámetros que faltan.")
        atras = c3.button("↩️ Atrás", width="stretch", disabled=not r)

    if atras:
        st.session_state.ses = deshacer_ultima(ses)
        st.rerun()
    if siguiente or usar_sugeridos:
        if valor is None:
            st.session_state.aviso = ("err", "Elige o escribe una respuesta para continuar.")
            st.rerun()
        nuevas = {p["campo"]: valor}
        if usar_sugeridos:
            for q in numericas[1:]:
                nuevas[q["campo"]] = q["valor_sugerido"]
        st.session_state.ses = aplicar_respuestas(ses, nuevas)
        st.rerun()


def cargar_contenido_desde_original(ses):
    nueva = sesion_vacia()
    nueva.update(original=ses["original"], analisis=ses["original"], nombre=ses["nombre"])
    return actualizar(nueva)


def widget_pregunta(p, clave):
    """Dibuja la pregunta según su tipo y devuelve el valor que espera el motor (o None)."""
    if p["tipo"] in ("opciones", "si_no"):
        etiquetas = p["etiquetas"] or [_txt(o) for o in p["opciones"]]
        indice = None
        if p.get("valor_sugerido") in p["opciones"]:
            indice = p["opciones"].index(p["valor_sugerido"])
        if len(etiquetas) <= 6:
            elegida = st.radio("Respuesta", etiquetas, index=indice, key=clave, label_visibility="collapsed")
        else:
            elegida = st.selectbox("Respuesta", etiquetas, index=indice, key=clave,
                                   placeholder="Elige una opción…", label_visibility="collapsed")
        return None if elegida is None else p["opciones"][etiquetas.index(elegida)]
    sugerido = p.get("valor_sugerido")
    if p["tipo"] == "entero":
        valor = st.number_input("Respuesta", value=None if sugerido is None else int(sugerido), step=1,
                                key=clave, label_visibility="collapsed", placeholder="Escribe un número entero")
        return None if valor is None else int(valor)
    valor = st.number_input("Respuesta", value=None if sugerido is None else float(sugerido),
                            key=clave, label_visibility="collapsed", placeholder="Escribe un número",
                            format="%g")
    if valor is None:
        return None
    return int(valor) if float(valor).is_integer() and p["campo"] != "prob_mutacion" else float(valor)


def caja_heuristica(ses):
    with st.container(border=True):
        st.markdown("<span class='etiqueta'>Pregunta R4 · cargar h(n)</span>", unsafe_allow_html=True)
        st.markdown("#### Pega la heurística h(n)")
        st.caption('Formato: {"objetivo_heuristica": "H", "heuristica": {"A": 6, "B": 7, "H": 0}}')
        texto = st.text_area("h(n)", height=120, label_visibility="collapsed",
                             placeholder='{"objetivo_heuristica": "H", "heuristica": {"A": 6, "B": 7, "H": 0}}')
        c1, c2 = st.columns(2)
        if c1.button("Cargar h(n)", type="primary", width="stretch"):
            nueva, errores = cargar_heuristica_texto(ses, texto or "")
            st.session_state.ses = nueva
            st.session_state.aviso = (("err", "**La heurística no se cargó:** " + " ".join(errores))
                                      if errores else ("ok", "✅ Heurística cargada."))
            st.rerun()
        if c2.button("↩️ Atrás", width="stretch"):
            st.session_state.ses = deshacer_ultima(ses)
            st.rerun()


def panel_motor(ses):
    plan = ses["plan"]
    seccion(4, "Explicación del motor de inferencia (antes de ejecutar)")
    if plan["reglas_activadas"]:
        filas = "\n".join(f"| **{x['id']}** | {x['si']} | {x['entonces']} | {x.get('detalle', '')} |"
                          for x in plan["reglas_activadas"])
        st.markdown("**Reglas activadas**\n\n| Regla | SI | ENTONCES | Detalle |\n|---|---|---|---|\n" + filas)
    exp = plan["experimento"]
    if exp:
        c1, c2 = st.columns(2)
        with c1:
            st.markdown(f"<div class='tarjeta'><div class='etiqueta'>Recomendado</div>"
                        f"<h4 style='margin:4px 0'>⭐ {exp['recomendado']}</h4>"
                        f"<div style='opacity:.8'>Experimento {exp['id']} · regla {exp['regla']}</div></div>",
                        unsafe_allow_html=True)
        with c2:
            contraste = ", ".join(exp["contraste"]) if exp["contraste"] else "ninguno"
            if exp["variantes"]:
                contraste = " vs ".join(v["nombre"] for v in exp["variantes"])
            st.markdown(f"<div class='tarjeta'><div class='etiqueta'>Contraste</div>"
                        f"<h4 style='margin:4px 0'>⚖️ {contraste}</h4>"
                        f"<div style='opacity:.8'>Se ejecutará: {', '.join(exp['ejecutar'])}</div></div>",
                        unsafe_allow_html=True)
        st.markdown(f"**Pregunta del experimento:** {exp['pregunta']}\n\n"
                    f"- **Hipótesis:** {exp['hipotesis']}\n"
                    f"- **Fundamento:** {exp['justificacion']}\n"
                    f"- **Condiciones:** {exp['condiciones']}")
    if plan["descartados"]:
        with st.expander(f"🚫 Técnicas descartadas ({len(plan['descartados'])})", expanded=True):
            for d in plan["descartados"]:
                extra = f" *Alternativa:* {d['alternativa']}" if d.get("alternativa") else ""
                st.markdown(f"- **{d['algoritmo'].replace('*', chr(92) + '*')}:** {d['motivo']}{extra}")
    if plan["avisos"]:
        st.warning("**Avisos:**\n\n" + "\n".join(f"- {x}" for x in plan["avisos"]))
    if plan["pedir_datos"]:
        st.error("**Falta corregir antes de ejecutar:**\n\n" + "\n".join(f"- {x}" for x in plan["pedir_datos"]))
        return
    if plan["listo"] and st.button("▶ Ejecutar experimento" if not ses["resultados"] else "▶ Volver a ejecutar", type="primary", width="stretch"):
        try:
            with st.spinner("Ejecutando algoritmos…"):
                ses["resultados"] = ejecutar_plan(plan)
            st.session_state.aviso_ejecucion = True
        except Exception as e:  # nunca romper la página por un error
            st.error(f"Ocurrió un error y se conservó la sesión: {type(e).__name__}: {e}")


def texto_algoritmo(r):
    """Evidencias de cada algoritmo: ruta/solución, orden, terminación."""
    if r.get("ruta"):
        titulo = "Ruta encontrada" if r["exito"] else "Recorrido (no llegó al objetivo)"
        ruta = " → ".join(_txt(n) for n in r["ruta"])
    elif r.get("mejor_estado") is not None:
        titulo, ruta = "Mejor solución", f"x = {r['mejor_estado']} (valor {r.get('mejor_valor')})"
    else:
        titulo, ruta = "Resultado", "Sin camino"
    etiqueta_orden = ("Orden de procesamiento (nodos extraídos de la frontera)" if r.get("tipo_orden") == "expandidos"
                      else f"Orden ({r.get('tipo_orden', 'estados visitados')})")
    orden = " → ".join(_txt(n) for n in (r.get("orden") or [])) or "—"
    return titulo, ruta, etiqueta_orden, orden


def panel_resultados(ses):
    resultados, plan = ses["resultados"], ses["plan"]
    seccion("5 y 6", "Resultados y comparación")
    plt.close("all")  # libera las figuras de la ejecución anterior
    pestanas = st.tabs([f"🔹 {r['algoritmo']}" for r in resultados] + ["📊 Comparación"])
    for pestana, r in zip(pestanas, resultados):
        with pestana:
            titulo, ruta, etiqueta_orden, orden = texto_algoritmo(r)
            (st.success if r.get("exito") else st.warning)(f"**{titulo}:** {ruta}")
            st.markdown(f"**{etiqueta_orden}:** {orden}\n\n**Condición de terminación:** {r.get('terminacion')}")
            if r.get("mensaje") and not r["mensaje"].startswith(("Ruta", "Sin camino", "Mejor solución")):
                st.info(f"**Nota:** {r['mensaje']}")
            if r["algoritmo"].startswith("HC") or r["algoritmo"] == "Hill Climbing":
                st.caption("En Hill Climbing el peso de la arista se usa como f(A,B), el valor del estado al que "
                           "se llega; no es un costo acumulado g(n).")
            st.pyplot(dibujar(r, plan["entrada"]), width="stretch")
            if r.get("historial_valor") is not None and r["algoritmo"] != "Algoritmo genético":
                st.pyplot(grafica_convergencia(r), width="stretch")
            st.markdown("**Métricas**")
            st.dataframe(tabla_resumen(r).astype(str), hide_index=True, width="stretch")
            if r["algoritmo"] == "A*" and r.get("g_final"):
                st.markdown("**g(n) final (mejor costo acumulado conocido):** "
                            + ", ".join(f"g({n}) = {c}" for n, c in r["g_final"].items()))
            if r["algoritmo"] in ("Greedy", "A*"):
                st.caption("Frontera de clase: " + ("(h(n), nodo) → sale el menor h(n)." if r["algoritmo"] == "Greedy"
                           else "(f(n), h(n), nodo) → sale el menor f(n) = g(n) + h(n); si empata, el menor h(n).")
                           + " El algoritmo termina cuando el objetivo es EXTRAÍDO de la frontera.")
            if r.get("pasos"):
                titulo_tabla = ("Tabla de iteraciones (Paso | Extrae | N(x) | …)" if r["algoritmo"] in ("Greedy", "A*")
                                else "Traza paso a paso")
                with st.expander(titulo_tabla, expanded=r["algoritmo"] in ("Greedy", "A*")):
                    st.dataframe(pd.DataFrame(r["pasos"]).astype(str), hide_index=True, width="stretch")
    with pestanas[-1]:
        comp = comparar(resultados, plan["experimento"])
        st.markdown("**Tabla comparativa**")
        st.dataframe(comp["tabla"].reset_index().astype(str), hide_index=True, width="stretch")
        for fig in comp["figuras"]:
            st.pyplot(fig, width="stretch")
        st.markdown("#### Conclusión automática")
        st.markdown(comp["conclusion"].replace("\n", "\n\n"))
        if comp["advertencias"]:
            st.warning("**Advertencias:**\n\n" + "\n".join(f"- {a}" for a in comp["advertencias"]))


# ============================================================================
# Página principal
# ============================================================================
def main():
    st.set_page_config(page_title="Sistema experto IA", page_icon="🧠", layout="wide")
    st.markdown(CSS, unsafe_allow_html=True)
    for clave, valor in (("ses", sesion_vacia()), ("version", 0), ("ultimo_archivo", None), ("aviso", None)):
        if clave not in st.session_state:
            st.session_state[clave] = valor

    panel_carga()
    ses = st.session_state.ses

    st.markdown("<div class='hero'><h1>🧠 Sistema experto: búsqueda y optimización</h1>"
                "<p>Carga un problema en JSON. El sistema lo analiza, te pregunta lo que falta, explica qué "
                "reglas aplica y solo después ejecuta el experimento.</p></div>", unsafe_allow_html=True)
    barra_pasos(ses)

    if ses["analisis"] is None:
        st.info("👈 Empieza en la barra lateral (en celular, tócala con » arriba a la izquierda): sube un archivo JSON o elige uno de los ejemplos. "
                "Las preguntas aparecerán según el tipo de problema que contenga.")
        return

    try:
        panel_datos(ses)
        panel_preguntas(ses)
        if ses["plan"] is not None and ses["respuestas"].get("cargar_heuristica") is not True:
            panel_motor(ses)
            if ses["resultados"]:
                if st.session_state.pop("aviso_ejecucion", False):
                    st.rerun()  # redibuja la barra de avance con los pasos 5 y 6 completos
                panel_resultados(ses)
    except Exception as e:  # nunca cerrar la sesión por un error
        st.error(f"Ocurrió un error y se conservó la sesión: {type(e).__name__}: {e}")


main()
