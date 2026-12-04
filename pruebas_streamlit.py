"""
pruebas_streamlit.py  -  Prueba la página de Streamlit sin abrir el navegador (streamlit.testing.AppTest).
Revisa: los 18 ejemplos cargan sin error, un JSON inválido bloquea las preguntas,
un ambiguo pregunta la dirección y un caso completo llega hasta la comparación.
Uso:  python pruebas_streamlit.py
"""
import os
from streamlit.testing.v1 import AppTest

CARPETA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ejemplos_json")
APP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app_streamlit.py")


def abrir():
    at = AppTest.from_file(APP, default_timeout=60)
    at.run()
    return at


def cargar(at, nombre):
    at.sidebar.selectbox[0].select(nombre).run()
    at.sidebar.button[0].click().run()   # "Cargar ejemplo"
    assert not at.exception, at.exception
    return at


def texto(at):
    return " ".join(m.value for m in at.markdown) + " ".join(str(e.value) for e in at.error)


def siguiente(at, valor=None):
    if valor is not None:
        if at.main.radio:
            at.main.radio[0].set_value(valor).run()
        else:
            at.main.selectbox[0].select(valor).run()
    next(b for b in at.button if b.label == "Siguiente").click().run()
    assert not at.exception, at.exception


# 1) Todos los ejemplos cargan sin excepción
for nombre in sorted(f for f in os.listdir(CARPETA) if f.endswith(".json")):
    at = cargar(abrir(), nombre)
    bloqueado = "Preguntas bloqueadas" in texto(at)
    assert bloqueado == ("invalido" in nombre), f"{nombre}: bloqueo de preguntas incorrecto"
    print(f"ok  {nombre}  ({'bloqueado' if bloqueado else 'preguntas abiertas'})")

# 2) Inválido: no aparece el botón Siguiente
at = cargar(abrir(), "12_invalido_costo_negativo.json")
assert not any(b.label == "Siguiente" for b in at.button)

# 3) Ambiguo: la primera pregunta es la dirección (P3)
at = cargar(abrir(), "08_grafo_direccion_ambigua.json")
assert "dirigidas" in " ".join(m.value for m in at.markdown)

# 4) Flujo completo: 07 con heurística -> Greedy vs A* hasta la comparación
at = cargar(abrir(), "07_grafo_heuristica.json")
siguiente(at, "Evaluar heurísticas")
siguiente(at, "A")
siguiente(at, "H")
next(b for b in at.button if "Ejecutar experimento" in b.label).click().run()
assert not at.exception, at.exception
etiquetas = [t.label for t in at.tabs]
assert etiquetas == ["Greedy", "A*", "Comparación"], etiquetas
res = {r["algoritmo"]: r for r in at.session_state.ses["resultados"]}
assert res["Greedy"]["ruta"] == list("ACFH") and res["A*"]["ruta"] == list("ACEH"), "rutas esperadas de Greedy y A*"
print("ok  flujo completo 07 (Greedy A→C→F→H, A* A→C→E→H)")

# 5) Ejemplo de clase (Semana 7 y 8): S -> H con Greedy vs A*
at = cargar(abrir(), "15_grafo_clase_greedy_astar.json")
siguiente(at, "Evaluar heurísticas")
siguiente(at, "S")
siguiente(at, "H")
next(b for b in at.button if "Ejecutar experimento" in b.label).click().run()
assert not at.exception, at.exception
res = {r["algoritmo"]: r for r in at.session_state.ses["resultados"]}
assert res["Greedy"]["ruta"] == list("SBEH") and res["A*"]["ruta"] == list("SBDH"), "rutas de clase Greedy y A*"
assert res["A*"]["orden"] == list("SBDAH"), "orden de procesamiento de A* de la clase"
assert "Tabla de iteraciones" in " ".join(e.label for e in at.expander), "tabla de iteraciones visible"
print("ok  ejemplo de clase 15 (Greedy S→B→E→H costo 11, A* S→B→D→H costo 9)")
# 6) El usuario cambia el contraste (manual §8.1) y ve criterio y métricas antes de ejecutar (§7)
at = cargar(abrir(), "15_grafo_clase_greedy_astar.json")
siguiente(at, "Evaluar heurísticas")
siguiente(at, "S")
siguiente(at, "H")
assert "Criterio" in texto(at) and "memoria máxima (KB)" in texto(at), "criterio y métricas visibles antes de ejecutar"
selector = at.multiselect[0]
assert selector.value == ["A*"] and "UCS" in selector.options and "BFS" in selector.options
selector.set_value(["UCS", "A*"]).run()
next(b for b in at.button if "Ejecutar experimento" in b.label).click().run()
assert not at.exception, at.exception
etiquetas = [t.label for t in at.tabs]
assert etiquetas == ["Greedy", "UCS", "A*", "Comparación"], etiquetas
assert all(r.get("memoria_kb") is not None for r in at.session_state.ses["resultados"]), "memoria medida"
print("ok  contraste elegido por el usuario (Greedy + UCS + A*) y memoria medida")

# 7) Formato del manual §4.4 con listas de pares: pregunta la dirección y luego ejecuta A* vs UCS y Greedy
at = cargar(abrir(), "18_grafo_manual_pares_heuristica.json")
assert "se puede continuar" in texto(at), "la etiqueta de Ambiguo aclara que se puede continuar"
siguiente(at, "Sí, dirigidas")
siguiente(at, "Camino de menor costo")
siguiente(at, "S")
siguiente(at, "H")
next(b for b in at.button if "Ejecutar experimento" in b.label).click().run()
assert not at.exception, at.exception
res = {r["algoritmo"]: r for r in at.session_state.ses["resultados"]}
assert res["A*"]["ruta"] == list("SBDH") and res["UCS"]["costo_total"] == 9 and res["Greedy"]["costo_total"] == 11
print("ok  listas de pares del manual §4.4 (A* y UCS costo 9, Greedy costo 11)")
# 8) Sin tocar el contraste no aparece el aviso de cambio (01, menor costo); al quitar uno, sí
def aviso_contraste(at):
    return any("Cambiaste el contraste" in c.value for c in at.caption)
at = cargar(abrir(), "01_grafo_sin_costos.json")
siguiente(at, "Camino de menor costo (sin costos: cada conexión vale 1)")
siguiente(at, "A")
siguiente(at, "H")
siguiente(at, "No, usar solo técnicas compatibles")
assert at.multiselect and set(at.multiselect[0].value) == {"UCS", "DFS"}, "contraste propuesto UCS y DFS"
assert not aviso_contraste(at), "aviso falso de contraste"
next(b for b in at.button if "Ejecutar experimento" in b.label).click().run()
assert not at.exception and not aviso_contraste(at), "aviso falso después de ejecutar"
assert [r["algoritmo"] for r in at.session_state.ses["resultados"]] == ["BFS", "UCS", "DFS"]
at.multiselect[0].set_value(["UCS"]).run()
assert aviso_contraste(at), "debe avisar al quitar DFS"
print("ok  aviso de contraste solo cuando el usuario lo cambia")

# 9) Tabla de iteraciones sin texto cortado: se dibuja como tabla HTML con el texto completo
at = cargar(abrir(), "15_grafo_clase_greedy_astar.json")
siguiente(at, "Evaluar heurísticas")
siguiente(at, "S")
siguiente(at, "H")
next(b for b in at.button if "Ejecutar experimento" in b.label).click().run()
assert any("D: cand.7, conserva 5" in m.value and "class='traza'" in m.value for m in at.markdown), "texto completo en la traza de A*"
assert "Semana" not in texto(at), "sin referencias a 'Semana N'"
print("ok  traza de A* completa y sin 'Semana N'")

# 6) La vista del problema aparece al cargar (antes de responder) y no aparece con un JSON inválido
at = cargar(abrir(), "15_grafo_clase_greedy_astar.json")
assert len(at.get("imgs")) + len(at.get("pyplot")) >= 1 or "Vista del problema cargado" in texto(at), "falta la vista"
assert "Vista del problema cargado" in texto(at)
at = cargar(abrir(), "11_invalido_vecino_inexistente.json")
assert "Vista del problema cargado" not in texto(at)
print("ok  vista del problema al cargar (y oculta si el JSON es inválido)")
print("Todas las pruebas pasaron")
