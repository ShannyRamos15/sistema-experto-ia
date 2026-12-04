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

import html
import os

import matplotlib
matplotlib.use("Agg")  # dibujar sin ventana (necesario en servidor)
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from analisis import analizar_json, aplicar_direccion, agregar_heuristica
from motor import preguntas_pendientes, inferir, METAS, normalizar_nodo
from busquedas import ejecutar_busqueda
from optimizacion import ejecutar_optimizacion
from comparacion import dibujar, dibujar_problema, grafica_convergencia, tabla_resumen, comparar, NOMBRE_CRITERIO

CARPETA_EJEMPLOS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ejemplos_json")

ESTADOS = {
    "valido": ("Válido", "El archivo se puede usar tal como está.", "ok"),
    "ambiguo": ("Ambiguo · se puede continuar",
                "El archivo es correcto, pero falta un dato que no se puede deducir de él (por ejemplo, si el grafo "
                "es dirigido). No es un error: responde la pregunta y el sistema sigue normal.", "warn"),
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
# Diseño visual
# Paleta: tinta #0f172a, texto secundario #475569, fondo #f6f7fb, superficie #ffffff,
# borde #e2e8f0, acento índigo #4f46e5 (único color de marca), y colores de estado
# (verde = válido/hecho, ámbar = ambiguo, rojo = inválido/bloqueado).
# Tipografía: Inter para la interfaz y JetBrains Mono para la notación de clase
# (h(n), f(n) = g(n) + h(n), rutas y fronteras), así se distingue "texto" de "algoritmo".
# ============================================================================
CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap');
:root {
  --tinta:#0f172a; --texto2:#475569; --suave:#94a3b8; --fondo:#f6f7fb; --sup:#ffffff; --borde:#e2e8f0;
  --acento:#4f46e5; --acento-suave:#eef2ff; --acento-borde:#c7d2fe;
  --ok:#047857; --ok-suave:#ecfdf5; --ok-borde:#a7f3d0;
  --warn:#b45309; --warn-suave:#fffbeb; --warn-borde:#fde68a;
  --err:#b91c1c; --err-suave:#fef2f2; --err-borde:#fecaca;
  --mono:'JetBrains Mono', ui-monospace, monospace;
}
html, body, [class*="css"], .stMarkdown, button, input, textarea, select { font-family: 'Inter', system-ui, sans-serif; }
.block-container { padding-top: 1.6rem; padding-bottom: 4rem; max-width: 1080px; }
.traza { max-height: 520px; overflow: auto; border: 1px solid var(--borde); background: var(--sup); border-radius: 10px; margin: 4px 0 8px; }
.traza table { border-collapse: collapse; width: 100%; font-size: .82rem; margin: 0 !important; }
.traza th { position: sticky; top: 0; background: var(--fondo); color: var(--texto2); text-align: left; font-weight: 600;
  z-index: 1; white-space: nowrap; }
.traza th, .traza td { padding: 5px 8px !important; line-height: 1.35; border: 0; border-bottom: 1px solid var(--borde);
  vertical-align: top; overflow-wrap: break-word; word-break: normal; }
.traza td { white-space: normal; min-width: 70px; max-width: 240px; }
.traza td:first-child { min-width: 32px; }
header[data-testid="stHeader"] { background: var(--fondo); box-shadow: 0 1px 0 var(--borde); }
h1, h2, h3, h4 { letter-spacing: -0.01em; color: var(--tinta); }
code, .mono { font-family: var(--mono) !important; }

/* ---------- Encabezado ---------- */
.encabezado { display:flex; align-items:center; gap:18px; background:var(--sup); border:1px solid var(--borde);
  border-radius:16px; padding:20px 24px; margin-bottom:14px; position:relative; overflow:hidden; }
.encabezado::after { content:""; position:absolute; right:-40px; top:-40px; width:260px; height:200px; opacity:.55;
  background-image: radial-gradient(var(--acento-borde) 1.2px, transparent 1.2px); background-size:14px 14px;
  -webkit-mask-image: radial-gradient(circle at 70% 40%, #000 30%, transparent 70%);
          mask-image: radial-gradient(circle at 70% 40%, #000 30%, transparent 70%); }
.logo { flex:0 0 52px; height:52px; border-radius:14px; background:var(--acento-suave); display:flex;
  align-items:center; justify-content:center; border:1px solid var(--acento-borde); }
.encabezado .ceja { font-size:.74rem; font-weight:600; letter-spacing:.08em; text-transform:uppercase; color:var(--acento); }
.encabezado h1 { font-size:1.55rem; font-weight:700; margin:2px 0 4px 0; padding:0; line-height:1.2; }
.encabezado p { margin:0; color:var(--texto2); font-size:.95rem; max-width:640px; }

/* ---------- Barra de pasos ---------- */
.pasos { display:flex; align-items:flex-start; margin:6px 0 26px 0; padding:0 4px; }
.paso { flex:1; display:flex; flex-direction:column; align-items:center; position:relative; text-align:center; }
.paso:not(:last-child)::after { content:""; position:absolute; top:14px; left:calc(50% + 18px); right:calc(-50% + 18px);
  height:2px; background:var(--borde); border-radius:2px; }
.paso.hecho:not(:last-child)::after { background:var(--ok-borde); }
.paso .punto { width:28px; height:28px; border-radius:50%; display:flex; align-items:center; justify-content:center;
  font-size:.8rem; font-weight:600; background:var(--sup); border:2px solid var(--borde); color:var(--suave); z-index:1; }
.paso .nombre { font-size:.76rem; margin-top:6px; color:var(--suave); font-weight:500; line-height:1.25; padding:0 4px; }
.paso.hecho .punto { background:var(--ok); border-color:var(--ok); color:#fff; }
.paso.hecho .nombre { color:var(--texto2); }
.paso.actual .punto { background:var(--acento); border-color:var(--acento); color:#fff; box-shadow:0 0 0 5px var(--acento-suave); }
.paso.actual .nombre { color:var(--acento); font-weight:600; }
.paso.bloq .punto { background:var(--err-suave); border-color:var(--err-borde); color:var(--err); }
.paso.bloq .nombre { color:var(--err); }

/* ---------- Encabezado de sección ---------- */
.sec { display:flex; gap:12px; align-items:flex-start; margin:30px 0 12px 0; }
.sec .num { flex:0 0 30px; height:30px; border-radius:9px; background:var(--tinta); color:#fff; font-weight:600;
  font-size:.85rem; display:flex; align-items:center; justify-content:center; margin-top:2px; }
.sec h3 { font-size:1.18rem; font-weight:650; margin:0; padding:0; }
.sec .ayuda { color:var(--texto2); font-size:.88rem; margin-top:2px; }

/* ---------- Tarjetas, estados y etiquetas ---------- */
.tarjeta { background:var(--sup); border:1px solid var(--borde); border-radius:14px; padding:16px 18px; margin-bottom:10px; }
.etiqueta { font-size:.7rem; font-weight:600; text-transform:uppercase; letter-spacing:.08em; color:var(--suave); }
.estado { border-radius:14px; padding:14px 18px; margin:4px 0 12px 0; border:1px solid; background:var(--sup); }
.estado .fila { display:flex; align-items:center; gap:10px; flex-wrap:wrap; }
.estado .archivo { font-family:var(--mono); font-size:.86rem; color:var(--tinta); }
.estado .resumen { color:var(--texto2); font-size:.9rem; margin-top:6px; }
.estado.ok { border-color:var(--ok-borde); } .estado.warn { border-color:var(--warn-borde); } .estado.err { border-color:var(--err-borde); }
.insignia { display:inline-flex; align-items:center; gap:6px; border-radius:999px; padding:3px 10px; font-size:.78rem; font-weight:600; }
.insignia.ok { background:var(--ok-suave); color:var(--ok); } .insignia.warn { background:var(--warn-suave); color:var(--warn); }
.insignia.err { background:var(--err-suave); color:var(--err); } .insignia.ac { background:var(--acento-suave); color:var(--acento); }
.punto-color { width:7px; height:7px; border-radius:50%; background:currentColor; display:inline-block; }
.datos { display:flex; flex-wrap:wrap; gap:6px; margin-top:10px; }
.dato { border:1px solid var(--borde); background:var(--fondo); border-radius:8px; padding:4px 10px; font-size:.82rem; color:var(--texto2); }
.dato b { color:var(--tinta); font-weight:600; }
.chips { display:flex; flex-wrap:wrap; gap:6px; margin:6px 0 12px 0; }
.chip { background:var(--acento-suave); border:1px solid var(--acento-borde); color:#3730a3; border-radius:999px; padding:3px 11px; font-size:.82rem; }
.chip b { font-weight:600; }
.bloqueo { display:flex; gap:12px; align-items:flex-start; border:1px dashed var(--err-borde); background:var(--err-suave);
  border-radius:14px; padding:16px 18px; color:#7f1d1d; }

/* ---------- Pregunta ---------- */
.progreso { display:flex; justify-content:space-between; align-items:center; }
.pregunta-titulo { font-size:1.2rem; font-weight:600; color:var(--tinta); margin:8px 0 4px 0; }
.pregunta-ayuda { color:var(--texto2); font-size:.88rem; margin-bottom:6px; }

/* ---------- Motor ---------- */
.tabla-reglas { width:100%; border-collapse:separate; border-spacing:0; border:1px solid var(--borde); border-radius:12px;
  overflow:hidden; font-size:.86rem; background:var(--sup); }
.tabla-reglas th { background:var(--fondo); color:var(--texto2); text-align:left; font-weight:600; font-size:.74rem;
  letter-spacing:.06em; text-transform:uppercase; padding:9px 12px; border-bottom:1px solid var(--borde); }
.tabla-reglas td { padding:10px 12px; border-bottom:1px solid var(--borde); vertical-align:top; color:var(--tinta); }
.tabla-reglas tr:last-child td { border-bottom:none; }
.tabla-reglas .id { font-family:var(--mono); font-weight:600; color:var(--acento); white-space:nowrap; }
.tabla-reglas .si { color:var(--texto2); }
.decision { display:grid; grid-template-columns:1fr 1fr; gap:12px; margin:14px 0 6px 0; }
.decision .tarjeta { margin:0; }
.decision .tarjeta.rec { border-color:var(--acento-borde); background:linear-gradient(180deg, var(--acento-suave), #fff 70%); }
.decision h4 { margin:6px 0 4px 0; font-size:1.25rem; font-weight:700; }
.decision .sub { color:var(--texto2); font-size:.84rem; }
.experimento { border-left:3px solid var(--acento); background:var(--sup); border-radius:0 12px 12px 0; padding:12px 16px; margin:10px 0; border-top:1px solid var(--borde); border-right:1px solid var(--borde); border-bottom:1px solid var(--borde); }
.experimento .preg { font-weight:600; color:var(--tinta); margin-bottom:8px; }
.experimento dl { display:grid; grid-template-columns:110px 1fr; gap:6px 12px; margin:0; font-size:.88rem; }
.experimento dt { color:var(--suave); font-weight:600; font-size:.74rem; text-transform:uppercase; letter-spacing:.06em; padding-top:2px; }
.experimento dd { margin:0; color:var(--tinta); }

/* ---------- Resultados ---------- */
.kpis { display:grid; grid-template-columns:repeat(4, 1fr); gap:10px; margin:6px 0 12px 0; }
.kpi { background:var(--sup); border:1px solid var(--borde); border-radius:12px; padding:10px 14px; }
.kpi .v { font-size:1.35rem; font-weight:700; color:var(--tinta); font-variant-numeric:tabular-nums; }
.kpi .v.ok { color:var(--ok); } .kpi .v.err { color:var(--err); }
.camino { display:flex; flex-wrap:wrap; align-items:center; gap:4px; margin:6px 0 2px 0; }
.nodo { font-family:var(--mono); font-size:.84rem; font-weight:600; background:var(--sup); border:1px solid var(--borde);
  border-radius:7px; padding:2px 8px; color:var(--tinta); }
.camino.ruta .nodo { background:var(--acento-suave); border-color:var(--acento-borde); color:#3730a3; }
.flecha { color:var(--suave); font-size:.8rem; }
.bloque-res { background:var(--sup); border:1px solid var(--borde); border-radius:12px; padding:12px 16px; margin-bottom:10px; }
.nota-clase { font-size:.84rem; color:var(--texto2); background:var(--fondo); border:1px solid var(--borde); border-radius:10px; padding:8px 12px; margin:8px 0; }
.nota-clase code { background:transparent; color:var(--acento); padding:0; font-size:.82rem; }

/* ---------- Bienvenida ---------- */
.bienvenida { display:grid; grid-template-columns:repeat(3, 1fr); gap:12px; margin:4px 0 16px 0; }
.bienvenida .tarjeta h4 { margin:8px 0 4px 0; font-size:1rem; font-weight:600; }
.bienvenida .tarjeta p { margin:0; color:var(--texto2); font-size:.87rem; }
.bienvenida .n { font-family:var(--mono); font-size:.78rem; color:var(--acento); font-weight:600; }

/* ---------- Componentes de Streamlit ---------- */
section[data-testid="stSidebar"] { border-right:1px solid var(--borde); }
section[data-testid="stSidebar"] .titulo-lateral { font-weight:700; font-size:1.05rem; color:var(--tinta); margin:4px 0 2px 0; }
section[data-testid="stSidebar"] .sub-lateral { color:var(--texto2); font-size:.84rem; margin-bottom:10px; }
[data-testid="stFileUploaderDropzone"] { background:var(--sup); border:1.5px dashed var(--acento-borde); border-radius:12px; }
.stButton > button { border-radius:10px; font-weight:500; min-height:2.6rem; border-color:var(--borde); }
.stButton > button[kind="primary"] { background:var(--acento); border-color:var(--acento); font-weight:600; }
.stButton > button[kind="primary"]:hover { background:#4338ca; border-color:#4338ca; }
[data-testid="stExpander"] details { border-radius:12px; border-color:var(--borde); background:var(--sup); }
[data-testid="stExpander"] summary p { font-weight:500; }
div[data-testid="stVerticalBlockBorderWrapper"]:has(> div > div > div > div .progreso) { border-color:var(--acento-borde); }
[data-testid="stTabs"] button[role="tab"] p { font-weight:500; font-size:.92rem; }
[data-testid="stTabs"] button[role="tab"][aria-selected="true"] p { color:var(--acento); font-weight:600; }
/* Cargador de archivos en español */
[data-testid="stFileUploaderDropzone"] button [data-testid="stMarkdownContainer"] p { font-size:0 !important; }
[data-testid="stFileUploaderDropzone"] button [data-testid="stMarkdownContainer"] p::after { content:"Elegir archivo"; font-size:.9rem; }
[data-testid="stFileUploaderDropzoneInstructions"] span { font-size:0 !important; }
[data-testid="stFileUploaderDropzoneInstructions"] span::after { content:"o arrástralo aquí · .json"; font-size:.8rem; color:#64748b; }
[data-baseweb="tab-list"] { gap:6px !important; }
[data-baseweb="tab"] { padding:8px 14px !important; }
.nodo { font-size:.84rem !important; line-height:1.4; }
[data-testid="stDataFrame"] { border:1px solid var(--borde); border-radius:10px; overflow:hidden; }
[data-testid="stRadio"] label { padding:4px 0; }
.paso-movil { display:none; }
[data-testid="stRadio"] div[role="radiogroup"][aria-orientation] { gap:6px 14px; flex-wrap:wrap; }
iframe[height="0"] { display:none; }
.pie { color:var(--suave); font-size:.78rem; line-height:1.5; }

@media (max-width: 760px) {
  .encabezado { padding:16px; } .encabezado h1 { font-size:1.25rem; } .logo { display:none; }
  .paso .nombre { display:none; } .pasos { margin-bottom:8px; }
  .paso-movil { display:block; text-align:center; font-size:.82rem; color:var(--texto2); margin-bottom:18px; }
  .bienvenida .tarjeta { padding:12px 14px; }
  .decision, .bienvenida { grid-template-columns:1fr; }
  .kpis { grid-template-columns:repeat(2, 1fr); }
  .experimento dl { grid-template-columns:1fr; }
}
</style>
"""

# Logotipo: un grafo pequeño (nodos y aristas), el objeto con el que trabaja el sistema
LOGO_SVG = """<svg width="30" height="30" viewBox="0 0 32 32" fill="none" aria-hidden="true">
<path d="M7 9 L16 6 L25 12 M7 9 L11 23 L25 12 M16 6 L11 23 M11 23 L23 25" stroke="#818cf8" stroke-width="1.6"/>
<circle cx="7" cy="9" r="3.2" fill="#4f46e5"/><circle cx="16" cy="6" r="2.6" fill="#fff" stroke="#4f46e5" stroke-width="1.6"/>
<circle cx="25" cy="12" r="2.6" fill="#fff" stroke="#4f46e5" stroke-width="1.6"/>
<circle cx="11" cy="23" r="2.6" fill="#fff" stroke="#4f46e5" stroke-width="1.6"/><circle cx="23" cy="25" r="3.2" fill="#047857"/></svg>"""

# Lo que se hace en cada sección (una línea, en lenguaje simple)
AYUDA_SECCION = {
    2: "Qué encontró el sistema en tu archivo y si se puede usar.",
    3: "El sistema solo pregunta lo que el archivo no dice. Responde una a la vez.",
    4: "Qué reglas SI–ENTONCES se activaron y qué experimento se propone, antes de ejecutar.",
    5: "Un resultado por algoritmo con su gráfica y la tabla de iteraciones, y al final la comparación.",
}

EJEMPLOS_RAPIDOS = [
    ("15_grafo_clase_greedy_astar.json", "Greedy vs A*", "Ejemplo de clase S → H"),
    ("05_laberinto_con_salida.json", "Laberinto", "BFS y DFS en una cuadrícula"),
    ("14_grafo_hill_climbing.json", "Hill Climbing", "Maximizar en un grafo"),
]


def _e(texto):
    """Escapa texto del usuario antes de ponerlo en HTML."""
    return html.escape(str(texto))


def seccion(numero, titulo, clave_ayuda=None):
    ayuda = AYUDA_SECCION.get(clave_ayuda if clave_ayuda is not None else numero, "")
    st.markdown(f"<div class='sec'><div class='num'>{numero}</div><div><h3>{titulo}</h3>"
                f"<div class='ayuda'>{ayuda}</div></div></div>", unsafe_allow_html=True)


def barra_pasos(ses):
    """Indicador de avance: en qué paso del flujo va el usuario."""
    a = ses["analisis"]
    invalido = a is not None and a["estado"] == "invalido"
    estados = ["hecho" if a else "actual",                                   # 1 cargar
               "bloq" if invalido else ("hecho" if a else "")]               # 2 datos
    if a is None or invalido:
        estados.append("bloq" if invalido else "")
    else:
        estados.append("actual" if ses["preguntas"] else "hecho")           # 3 preguntas
    plan = ses["plan"]
    estados.append("hecho" if ses["resultados"] else ("actual" if plan else ""))  # 4 motor
    estados += ["hecho" if ses["resultados"] else ""] * 2                   # 5 y 6
    nombres = ["Cargar JSON", "Datos detectados", "Preguntas", "Motor de inferencia", "Resultados", "Comparación"]
    partes = []
    for i, (n, e) in enumerate(zip(nombres, estados), start=1):
        marca = "✓" if e == "hecho" else ("!" if e == "bloq" else str(i))
        partes.append(f"<div class='paso {e}'><div class='punto'>{marca}</div><div class='nombre'>{n}</div></div>")
    i_actual = next((i for i, e in enumerate(estados) if e in ("actual", "bloq")), len(estados) - 1)
    st.markdown(f"<div class='pasos'>{''.join(partes)}</div>"
                f"<div class='paso-movil'>Paso {i_actual + 1} de 6 · <b>{nombres[i_actual]}</b></div>",
                unsafe_allow_html=True)


def camino_html(nodos, es_ruta=False):
    """Ruta u orden como fichas de nodos unidas por flechas (notación de clase)."""
    if not nodos:
        return "<span class='nodo'>—</span>"
    flecha = "<span class='flecha'>→</span>"
    return (f"<div class='camino{' ruta' if es_ruta else ''}'>"
            + flecha.join(f"<span class='nodo'>{_e(_txt(n))}</span>" for n in nodos) + "</div>")


# ============================================================================
# Secciones de la página
# ============================================================================
def cargar_ejemplo(nombre):
    with open(os.path.join(CARPETA_EJEMPLOS, nombre), "rb") as f:
        st.session_state.ses = cargar_contenido(f.read(), nombre)
    st.session_state.aviso = None


def panel_carga():
    """Barra lateral: subir archivo, elegir ejemplo o reiniciar."""
    with st.sidebar:
        st.markdown("<div class='etiqueta'>Paso 1</div><div class='titulo-lateral'>Cargar problema</div>"
                    "<div class='sub-lateral'>Sube tu archivo .json o usa uno de los ejemplos.</div>",
                    unsafe_allow_html=True)
        archivo = st.file_uploader("Archivo JSON (máx. 5 MB)", type=["json"], key=f"subida_{st.session_state.version}")
        if archivo is not None and st.session_state.ultimo_archivo != (archivo.name, archivo.size):
            st.session_state.ultimo_archivo = (archivo.name, archivo.size)
            st.session_state.ses = cargar_contenido(archivo.getvalue(), archivo.name)
            st.session_state.aviso = None
        ejemplos = ejemplos_disponibles()
        elegido = st.selectbox("Ejemplos incluidos", ["—"] + ejemplos, key=f"ejemplo_{st.session_state.version}")
        if st.button("Cargar ejemplo", width="stretch", disabled=elegido == "—"):
            cargar_ejemplo(elegido)
            st.rerun()
        st.divider()
        if st.button("Reiniciar todo", width="stretch", icon=":material/restart_alt:"):
            st.session_state.ses = sesion_vacia()
            st.session_state.version += 1  # limpia el cargador de archivos y la lista de ejemplos
            st.session_state.ultimo_archivo = None
            st.session_state.aviso = None
            st.rerun()
        st.markdown("<div class='pie'><b>Proyecto integrador</b> · Fundamentos de IA<br>"
                    "Leonardo Díaz · Valeria Lagunas · Luis Hernández · Shanny Ramos</div>",
                    unsafe_allow_html=True)


def panel_bienvenida():
    """Estado vacío: explica el flujo en tres pasos y ofrece ejemplos de un clic."""
    st.markdown("<div class='etiqueta' style='margin:6px 0 8px 0'>Prueba rápida con un ejemplo</div>",
                unsafe_allow_html=True)
    disponibles = set(ejemplos_disponibles())
    cols = st.columns(len(EJEMPLOS_RAPIDOS))
    for col, (archivo, titulo, sub) in zip(cols, EJEMPLOS_RAPIDOS):
        if archivo in disponibles and col.button(f"**{titulo}**  \n{sub}", key=f"rapido_{archivo}", width="stretch"):
            cargar_ejemplo(archivo)
            st.rerun()
    st.caption("O sube tu propio archivo en el panel de la izquierda (en celular, ábrelo con el botón » de arriba).")
    pasos = [("01", "Carga un problema", "Un grafo, un árbol, un laberinto o un problema de optimización en JSON."),
             ("02", "Responde lo que falta", "El sistema experto pregunta solo los datos que no vienen en el archivo."),
             ("03", "Revisa la decisión", "Antes de ejecutar ves qué reglas se activaron y por qué se eligió cada algoritmo.")]
    st.markdown("<div class='etiqueta' style='margin:18px 0 8px 0'>Cómo funciona</div><div class='bienvenida'>" + "".join(
        f"<div class='tarjeta'><span class='n'>{n}</span><h4>{t}</h4><p>{d}</p></div>" for n, t, d in pasos)
        + "</div>", unsafe_allow_html=True)


def panel_datos(ses):
    seccion(2, "Datos detectados")
    a = ses["analisis"]
    titulo, explicacion, clase = ESTADOS.get(a["estado"], (a["estado"], "", "warn"))
    h = a["hechos"]
    datos = ""
    if a["estado"] != "invalido":
        resumen = [("Estructura", h.get("estructura")), ("Nodos", h.get("num_nodos")), ("Aristas", h.get("num_aristas")),
                   ("Dirigido", _si_no(h.get("dirigido"))), ("Costos", _si_no(h.get("tiene_costos"))),
                   ("h(n) hacia", h.get("objetivo_heuristica"))]
        datos = "<div class='datos'>" + "".join(f"<span class='dato'>{k} <b>{_e(v)}</b></span>"
                                                for k, v in resumen if v is not None) + "</div>"
    st.markdown(f"<div class='estado {clase}'><div class='fila'>"
                f"<span class='insignia {clase}'><span class='punto-color'></span>{titulo}</span>"
                f"<span class='archivo'>{_e(ses['nombre'])}</span></div>"
                f"<div class='resumen'>{explicacion}"
                f"{'' if a['estado'] == 'invalido' else ' ' + _e(a['resumen'])}</div>{datos}</div>",
                unsafe_allow_html=True)
    if a["errores"]:
        st.error("**Qué corregir en el archivo:**\n\n" + "\n".join(f"- {e}" for e in a["errores"]))
    if a["avisos"]:
        st.warning("**Avisos:**\n\n" + "\n".join(f"- {x}" for x in a["avisos"]))
    if a["estado"] == "invalido":
        return
    filas = [("Estructura", h.get("estructura")), ("Formato", a.get("formato")),
             ("Dirigido", _si_no(h.get("dirigido"))), ("Es árbol", _si_no(h.get("es_arbol"))),
             ("Conexo", _si_no(h.get("conexo"))), ("Nodos / celdas", h.get("num_nodos")),
             ("Aristas", h.get("num_aristas")), ("Tiene costos", _si_no(h.get("tiene_costos"))),
             ("Costos iguales", _si_no(h.get("costos_iguales"))),
             ("Tiene heurística", _si_no(h.get("tiene_heuristica"))),
             ("h(n) es para llegar a", h.get("objetivo_heuristica")),
             ("h(n) admisible", _si_no(h.get("heuristica_admisible")))]
    filas = [(k, str(v)) for k, v in filas if v is not None]
    with st.expander("Ver todos los hechos detectados"):
        st.dataframe(pd.DataFrame(filas, columns=["Dato detectado", "Valor"]), hide_index=True, width="stretch")
    panel_vista(ses)


def panel_vista(ses):
    """Muestra el grafo / árbol / laberinto cargado ANTES de las preguntas, para responderlas viéndolo."""
    a, r = ses["analisis"], ses["respuestas"]
    try:
        inicio = normalizar_nodo(r.get("inicio"), a) if r.get("inicio") is not None else None
        objetivo = normalizar_nodo(r.get("objetivo"), a) if r.get("objetivo") is not None else None
        fig = dibujar_problema(a, inicio, objetivo)
    except Exception as e:  # la vista nunca debe impedir seguir con las preguntas
        st.warning(f"No se pudo dibujar el problema: {type(e).__name__}: {e}")
        return
    if fig is None:
        return
    st.markdown("<div class='etiqueta' style='margin:14px 0 6px 0'>Vista del problema cargado</div>",
                unsafe_allow_html=True)
    with st.container(border=True):
        # Grafos grandes y apaisados usan todo el ancho; los pequeños y los laberintos (cuadrados) van centrados
        ancho, alto = fig.get_size_inches()
        _, centro, _ = st.columns([1, 30, 1] if ancho >= 8 and ancho / alto > 1.4 else [1, 4, 1])
        centro.pyplot(fig, width="stretch")
        st.caption("Usa esta vista para responder las preguntas de abajo (inicio, objetivo, dirección, etc.). "
                   "Cuando elijas inicio y objetivo, aparecerán marcados aquí.")
    plt.close(fig)


def panel_preguntas(ses):
    seccion(3, "Preguntas")
    a = ses["analisis"]
    if a["estado"] == "invalido":
        st.markdown("<div class='bloqueo'><div style='font-size:1.1rem'>🔒</div><div>"
                    "<b>Preguntas bloqueadas: el archivo JSON no es válido.</b><br>"
                    "Corrige lo que se indica arriba y sube un JSON válido (o elige un ejemplo) para continuar."
                    "</div></div>", unsafe_allow_html=True)
        return

    r = ses["respuestas"]
    if r:
        chips = "".join(f"<span class='chip'>{_e(NOMBRES_CAMPOS.get(c, c))}: <b>{_e(_valor_legible(c, v))}</b></span>"
                        for c, v in r.items())
        st.markdown(f"<div class='etiqueta'>Tus respuestas</div><div class='chips'>{chips}</div>",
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
        if not r:
            st.info("No hace falta preguntar nada: el archivo ya tiene todo lo necesario.")
            return
        st.markdown("<span class='insignia ok'><span class='punto-color'></span>Preguntas completas</span>",
                    unsafe_allow_html=True)
        c1, c2, _ = st.columns([1, 1, 1.2])
        if c1.button("Deshacer", width="stretch", icon=":material/undo:", help="Quita la última respuesta"):
            st.session_state.ses = deshacer_ultima(ses)
            st.rerun()
        if c2.button("Cambiar todas", width="stretch", icon=":material/edit:"):
            st.session_state.ses = cargar_contenido_desde_original(ses)
            st.rerun()
        return

    # Una pregunta a la vez: la primera pendiente según el motor
    p = ses["preguntas"][0]
    numero = len(r) + 1
    restantes = len(ses["preguntas"]) - 1
    with st.container(border=True):
        # El motor genera preguntas según cada respuesta, así que solo se avisa cuando ya se sabe cuántas faltan
        quedan = ("" if restantes == 0 else
                  f"<span class='insignia ac'>quedan {restantes} más</span>" if restantes > 1
                  else "<span class='insignia ac'>queda 1 más</span>")
        st.markdown(f"<div class='progreso'><span class='etiqueta'>Pregunta {numero} · {_e(p['id'])}</span>"
                    f"{quedan}</div>"
                    f"<div class='pregunta-titulo'>{_e(p['texto'])}</div>"
                    + (f"<div class='pregunta-ayuda'>{_e(p['ayuda'])}</div>" if p.get("ayuda") else ""),
                    unsafe_allow_html=True)
        valor = widget_pregunta(p, clave=f"preg_{p['id']}_{numero}_{st.session_state.version}")
        numericas = [q for q in ses["preguntas"] if q["tipo"] in ("entero", "numero")]
        muestra_sugeridos = p["tipo"] in ("entero", "numero") and len(numericas) > 1
        c1, c2, c3 = st.columns([1.2, 1.4, 0.8])
        siguiente = c1.button("Siguiente", type="primary", width="stretch", icon=":material/arrow_forward:")
        usar_sugeridos = muestra_sugeridos and c2.button(
            "Usar sugeridos en el resto", width="stretch",
            help="Acepta este valor y los valores sugeridos de los parámetros que faltan.")
        atras = c3.button("Atrás", width="stretch", disabled=not r, icon=":material/arrow_back:")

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
        cortas = all(len(str(x)) <= 8 for x in etiquetas)
        if len(etiquetas) <= 6 or (cortas and len(etiquetas) <= 16):
            # Nodos o celdas cortas: botones en una fila (un clic) en lugar de una lista desplegable
            elegida = st.radio("Respuesta", etiquetas, index=indice, key=clave, label_visibility="collapsed",
                               horizontal=cortas)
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
        st.markdown("<div class='progreso'><span class='etiqueta'>Pregunta R4 · cargar h(n)</span></div>"
                    "<div class='pregunta-titulo'>Pega la heurística h(n)</div>"
                    "<div class='pregunta-ayuda'>Formato: <code>{\"objetivo_heuristica\": \"H\", "
                    "\"heuristica\": {\"A\": 6, \"B\": 7, \"H\": 0}}</code></div>", unsafe_allow_html=True)
        texto = st.text_area("h(n)", height=120, label_visibility="collapsed",
                             placeholder='{"objetivo_heuristica": "H", "heuristica": {"A": 6, "B": 7, "H": 0}}')
        c1, c2, _ = st.columns([1.2, 0.8, 1.4])
        if c1.button("Cargar h(n)", type="primary", width="stretch"):
            nueva, errores = cargar_heuristica_texto(ses, texto or "")
            st.session_state.ses = nueva
            st.session_state.aviso = (("err", "**La heurística no se cargó:** " + " ".join(errores))
                                      if errores else ("ok", "Heurística cargada."))
            st.rerun()
        if c2.button("Atrás", width="stretch", icon=":material/arrow_back:"):
            st.session_state.ses = deshacer_ultima(ses)
            st.rerun()


ALGORITMOS_RUTA = ("BFS", "DFS", "UCS", "Greedy", "A*")
NOMBRE_METRICA = {"exito": "éxito", "longitud": "longitud del camino", "costo_total": "costo total",
                  "nodos_expandidos": "nodos expandidos", "tiempo_ms": "tiempo (ms)", "mejor_valor": "mejor valor",
                  "evaluaciones": "evaluaciones de la función", "iteraciones": "iteraciones o generaciones",
                  "reinicios_usados": "reinicios", "memoria_kb": "memoria máxima (KB)"}


def elegir_contraste(exp):
    """
    Manual §8.1: el usuario puede seleccionar los algoritmos del experimento.
    El recomendado queda fijo (la hipótesis habla de él); el contraste se puede cambiar,
    pero solo entre algoritmos compatibles con estos datos.
    """
    if "contraste_motor" not in exp:
        exp["contraste_motor"] = list(exp["contraste"])  # lo que propusieron las reglas
    opciones = [a for a in exp.get("compatibles_busqueda", []) if a != exp["recomendado"]]
    if not opciones:
        return
    elegidos = st.multiselect(
        f"Algoritmos de contraste (el recomendado, {exp['recomendado']}, siempre se ejecuta)",
        opciones, default=[a for a in exp["contraste_motor"] if a in opciones],
        key=f"contraste_{st.session_state.version}_{exp['regla']}",
        help="Solo aparecen los algoritmos compatibles con estos datos. Las reglas proponen un contraste; puedes cambiarlo.")
    if set(elegidos) == set(exp["contraste_motor"]):
        exp["contraste"] = list(exp["contraste_motor"])   # sin cambios: el orden que propusieron las reglas
    else:
        exp["contraste"] = [a for a in opciones if a in elegidos]
    exp["ejecutar"] = [exp["recomendado"]] + exp["contraste"]
    # Se compara como conjunto: el orden en que se muestran no cuenta como cambio
    if set(exp["contraste"]) != set(exp["contraste_motor"]):
        st.caption("Cambiaste el contraste que propusieron las reglas ("
                   + (", ".join(exp["contraste_motor"]) or "ninguno") + "). La hipótesis original puede no aplicar a todos.")


def panel_motor(ses):
    plan = ses["plan"]
    seccion(4, "Motor de inferencia")
    if plan["reglas_activadas"]:
        filas = "".join(f"<tr><td class='id'>{_e(x['id'])}</td><td class='si'>{_e(x['si'])}</td>"
                        f"<td>{_e(x['entonces'])}</td><td class='si'>{_e(x.get('detalle', ''))}</td></tr>"
                        for x in plan["reglas_activadas"])
        st.markdown("<div class='etiqueta' style='margin-bottom:6px'>Reglas activadas</div>"
                    "<table class='tabla-reglas'><thead><tr><th>Regla</th><th>SI</th><th>ENTONCES</th>"
                    f"<th>Detalle</th></tr></thead><tbody>{filas}</tbody></table>", unsafe_allow_html=True)
    exp = plan["experimento"]
    if exp:
        contraste = ", ".join(exp["contraste"]) if exp["contraste"] else "ninguno"
        if exp["variantes"]:
            contraste = " vs ".join(v["nombre"] for v in exp["variantes"])
        st.markdown(
            "<div class='decision'>"
            f"<div class='tarjeta rec'><span class='insignia ac'>Recomendado</span><h4>{_e(exp['recomendado'])}</h4>"
            f"<div class='sub'>Experimento {_e(exp['id'])} · regla {_e(exp['regla'])}</div></div>"
            f"<div class='tarjeta'><span class='etiqueta'>Contraste</span><h4>{_e(contraste)}</h4>"
            f"<div class='sub'>Se ejecutará: {_e(', '.join(exp['ejecutar']))}</div></div></div>"
            f"<div class='experimento'><div class='preg'>{_e(exp['pregunta'])}</div><dl>"
            f"<dt>Hipótesis</dt><dd>{_e(exp['hipotesis'])}</dd>"
            f"<dt>Criterio</dt><dd>{_e(NOMBRE_CRITERIO.get(exp['criterio'], exp['criterio']))}</dd>"
            f"<dt>Métricas</dt><dd>{_e(', '.join(NOMBRE_METRICA.get(m, m) for m in exp['metricas']))}</dd>"
            f"<dt>Fundamento</dt><dd>{_e(exp['justificacion'])}</dd>"
            f"<dt>Condiciones</dt><dd>{_e(exp['condiciones'])}</dd></dl></div>", unsafe_allow_html=True)
    if plan["descartados"]:
        with st.expander(f"Técnicas descartadas ({len(plan['descartados'])})"):
            for d in plan["descartados"]:
                extra = f" *Alternativa:* {d['alternativa']}" if d.get("alternativa") else ""
                st.markdown(f"- **{d['algoritmo'].replace('*', chr(92) + '*')}:** {d['motivo']}{extra}")
    if plan["avisos"]:
        st.warning("**Avisos:**\n\n" + "\n".join(f"- {x}" for x in plan["avisos"]))
    if plan["pedir_datos"]:
        st.error("**Falta corregir antes de ejecutar:**\n\n" + "\n".join(f"- {x}" for x in plan["pedir_datos"]))
        return
    if exp and not exp["variantes"] and exp["recomendado"] in ALGORITMOS_RUTA:
        elegir_contraste(exp)
    etiqueta = "Ejecutar experimento" if not ses["resultados"] else "Volver a ejecutar"
    if plan["listo"] and st.button(etiqueta, type="primary", width="stretch", icon=":material/play_arrow:"):
        try:
            with st.spinner("Ejecutando algoritmos…"):
                ses["resultados"] = ejecutar_plan(plan)
            st.session_state.aviso_ejecucion = True
        except Exception as e:  # nunca romper la página por un error
            st.error(f"Ocurrió un error y se conservó la sesión: {type(e).__name__}: {e}")


def kpis_html(r):
    """Cuatro números clave arriba de cada resultado."""
    if r.get("mejor_estado") is not None and not r.get("ruta"):
        tarjetas = [("Mejor x", r["mejor_estado"], ""), ("Valor", r.get("mejor_valor"), ""),
                    ("Generaciones / pasos", len(r.get("pasos") or []), ""),
                    ("Resultado", "Terminó", "ok")]
    else:
        exito = r.get("exito")
        tarjetas = [("Resultado", "Llegó" if exito else "Sin ruta", "ok" if exito else "err"),
                    ("Costo de la ruta", r.get("costo_total") if r.get("costo_total") is not None else "—", ""),
                    ("Longitud (aristas)", r.get("longitud") if r.get("longitud") is not None else "—", ""),
                    ("Nodos procesados", r.get("nodos_expandidos", len(r.get("orden") or [])), "")]
    return "<div class='kpis'>" + "".join(
        f"<div class='kpi'><div class='etiqueta'>{k}</div><div class='v {c}'>{_e(v)}</div></div>"
        for k, v, c in tarjetas) + "</div>"


NOTA_CLASE = {
    "Greedy": "Búsqueda heurística · frontera <code>(h(n), nodo)</code>: sale el menor h(n). Los costos no se usan para decidir.",
    "A*": "Búsqueda heurística · frontera <code>(f(n), h(n), nodo)</code>: sale el menor <code>f(n) = g(n) + h(n)</code>; "
          "si empata, el menor h(n). Termina cuando el objetivo es <b>extraído</b> de la frontera.",
    "UCS": "Búsqueda no informada · cola de prioridad por <code>g(n)</code>, el costo acumulado desde el inicio.",
    "BFS": "Búsqueda no informada · fila FIFO: explora por niveles.",
    "DFS": "Búsqueda no informada · pila LIFO: profundiza primero por una rama.",
}


def tabla_traza_html(pasos):
    """
    Tabla de iteraciones en HTML: el texto largo se parte en líneas en lugar de cortarse
    (por ejemplo "g(C)=4, D: cand.7, conserva 5"). Desplaza en horizontal en celular y
    en vertical si hay muchos pasos; el encabezado queda fijo.
    """
    df = pd.DataFrame(pasos).astype(str)
    encabezado = "".join(f"<th>{_e(c)}</th>" for c in df.columns)
    filas = "".join("<tr>" + "".join(f"<td>{_e(v)}</td>" for v in fila) + "</tr>" for fila in df.itertuples(index=False))
    return (f"<div class='traza'><table><thead><tr>{encabezado}</tr></thead>"
            f"<tbody>{filas}</tbody></table></div>")


def panel_resultados(ses):
    resultados, plan = ses["resultados"], ses["plan"]
    st.markdown("<div id='resultados'></div>", unsafe_allow_html=True)
    seccion(5, "Resultados y comparación")
    if st.session_state.pop("ir_a_resultados", False):
        # Lleva la vista a los resultados después de ejecutar (si no, quedan fuera de la pantalla)
        components.html("<script>const d = window.parent.document; const r = d.getElementById('resultados');"
                        "if (r) { r.scrollIntoView({behavior: 'smooth', block: 'start'}); }</script>", height=0)
    plt.close("all")  # libera las figuras de la ejecución anterior
    pestanas = st.tabs([r["algoritmo"] for r in resultados] + ["Comparación"])
    for pestana, r in zip(pestanas, resultados):
        with pestana:
            st.markdown(kpis_html(r), unsafe_allow_html=True)
            if r.get("ruta") and r.get("intento_mejor"):
                # Hill Climbing: la mejor ruta puede venir de un reinicio, no del inicio elegido
                if r["intento_mejor"] > 1:
                    titulo = (f"Mejor recorrido · intento {r['intento_mejor']}, tras un reinicio aleatorio "
                              f"desde {_txt(r['ruta'][0])} (el inicio elegido fue {_txt(r['config']['inicio'])})")
                else:
                    titulo = "Mejor recorrido · desde el inicio elegido"
                if not r["exito"]:
                    titulo += " · no llegó al objetivo"
                cuerpo = camino_html(r["ruta"], es_ruta=True)
            elif r.get("ruta"):
                titulo = "Ruta encontrada" if r["exito"] else "Recorrido (no llegó al objetivo)"
                cuerpo = camino_html(r["ruta"], es_ruta=True)
            elif r.get("mejor_estado") is not None:
                titulo = "Mejor solución"
                cuerpo = f"<span class='nodo'>x = {_e(r['mejor_estado'])}</span> valor {_e(r.get('mejor_valor'))}"
            else:
                titulo, cuerpo = "Resultado", "<span class='insignia err'>Sin camino</span>"
            etiqueta_orden = ("Orden de procesamiento (nodos extraídos de la frontera)"
                              if r.get("tipo_orden") == "expandidos"
                              else f"Orden ({r.get('tipo_orden', 'estados visitados')})")
            nota = NOTA_CLASE.get(r["algoritmo"])
            st.markdown(f"<div class='bloque-res'><div class='etiqueta'>{titulo}</div>{cuerpo}"
                        f"<div class='etiqueta' style='margin-top:12px'>{_e(etiqueta_orden)}</div>"
                        f"{camino_html(r.get('orden') or [])}"
                        f"<div class='etiqueta' style='margin-top:12px'>Condición de terminación</div>"
                        f"<div style='font-size:.9rem'>{_e(r.get('terminacion'))}</div></div>"
                        + (f"<div class='nota-clase'>{nota}</div>" if nota else ""), unsafe_allow_html=True)
            if r.get("mensaje") and not r["mensaje"].startswith(("Ruta", "Sin camino", "Mejor solución")):
                st.info(f"**Nota:** {r['mensaje']}")
            if r["algoritmo"].startswith("HC") or r["algoritmo"] == "Hill Climbing":
                st.markdown("<div class='nota-clase'>En Hill Climbing el peso de la arista se usa como "
                            "<code>f(A,B)</code>, el valor del estado al que se llega; no es un costo acumulado "
                            "<code>g(n)</code>.</div>", unsafe_allow_html=True)
            if r["algoritmo"] == "A*" and r.get("g_final"):
                st.markdown("<div class='etiqueta'>g(n) final · mejor costo acumulado conocido</div><div class='camino'>"
                            + "".join(f"<span class='nodo'>g({_e(n)}) = {_e(c)}</span>" for n, c in r["g_final"].items())
                            + "</div>", unsafe_allow_html=True)
            if r.get("pasos"):
                es_clase = r["algoritmo"] in ("Greedy", "A*")
                titulo_tabla = ("Tabla de iteraciones · Paso | Extrae | N(x) | …" if es_clase else "Traza paso a paso")
                with st.expander(titulo_tabla, expanded=es_clase):
                    st.markdown(tabla_traza_html(r["pasos"]), unsafe_allow_html=True)
            with st.expander("Gráfica", expanded=True):
                st.pyplot(dibujar(r, plan["entrada"]), width="stretch")
                if r.get("historial_valor") is not None and r["algoritmo"] != "Algoritmo genético":
                    st.pyplot(grafica_convergencia(r), width="stretch")
            with st.expander("Todas las métricas"):
                st.dataframe(tabla_resumen(r).astype(str), hide_index=True, width="stretch")
    with pestanas[-1]:
        comp = comparar(resultados, plan["experimento"])
        st.markdown("<div class='etiqueta' style='margin:6px 0'>Conclusión automática</div>", unsafe_allow_html=True)
        with st.container(border=True):
            st.markdown(comp["conclusion"].replace("\n", "\n\n"))
        if comp["advertencias"]:
            st.warning("**Advertencias:**\n\n" + "\n".join(f"- {a}" for a in comp["advertencias"]))
        st.markdown("<div class='etiqueta' style='margin:10px 0 6px 0'>Tabla comparativa</div>", unsafe_allow_html=True)
        st.dataframe(comp["tabla"].reset_index().astype(str), hide_index=True, width="stretch")
        for fig in comp["figuras"]:
            st.pyplot(fig, width="stretch")


# ============================================================================
# Página principal
# ============================================================================
def main():
    st.set_page_config(page_title="Sistema experto · Fundamentos de IA", page_icon="🧠", layout="wide")
    st.markdown(CSS, unsafe_allow_html=True)
    for clave, valor in (("ses", sesion_vacia()), ("version", 0), ("ultimo_archivo", None), ("aviso", None)):
        if clave not in st.session_state:
            st.session_state[clave] = valor

    panel_carga()
    ses = st.session_state.ses

    st.markdown(f"<div class='encabezado'><div class='logo'>{LOGO_SVG}</div><div>"
                "<div class='ceja'>Fundamentos de IA · Proyecto integrador</div>"
                "<h1>Sistema experto de búsqueda y optimización</h1>"
                "<p>Analiza tu problema, pregunta lo que falta, explica qué reglas aplica y solo después "
                "ejecuta los algoritmos.</p></div></div>", unsafe_allow_html=True)
    barra_pasos(ses)

    if ses["analisis"] is None:
        panel_bienvenida()
        return

    try:
        panel_datos(ses)
        panel_preguntas(ses)
        if ses["plan"] is not None and ses["respuestas"].get("cargar_heuristica") is not True:
            panel_motor(ses)
            if ses["resultados"]:
                if st.session_state.pop("aviso_ejecucion", False):
                    st.session_state.ir_a_resultados = True
                    st.rerun()  # redibuja la barra de avance con los pasos 5 y 6 completos
                panel_resultados(ses)
    except Exception as e:  # nunca cerrar la sesión por un error
        st.error(f"Ocurrió un error y se conservó la sesión: {type(e).__name__}: {e}")


main()
