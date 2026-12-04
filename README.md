# Sistema experto de búsqueda y optimización (Proyecto integrador, Fundamentos de IA)

Equipo: Leonardo Diaz, Valeria Lagunas, Luis Hernandez, Shanny Ramos.

El sistema carga un problema en JSON, lo analiza, pregunta lo que falta, aplica reglas SI–ENTONCES
para elegir un experimento (nunca ejecuta todos los algoritmos), explica su decisión **antes** de ejecutar
y muestra, por algoritmo, la gráfica, la traza paso a paso, el orden de búsqueda, la ruta o mejor solución,
las métricas y la condición de terminación. Al final compara los resultados y escribe una conclusión automática.

## Cómo correrlo

La interfaz principal ahora es una **página web con Streamlit** (`app_streamlit.py`).
La interfaz de Gradio (`app.py`) se conserva como respaldo. Los módulos son los mismos para las dos.

### 1. En tu computadora
Necesitas Python 3.10 o más nuevo. En una terminal, dentro de esta carpeta:
```bash
pip install -r requirements.txt
streamlit run app_streamlit.py
```
Se abre sola en el navegador en http://localhost:8501. Para detenerla: `Ctrl + C` en la terminal.

### 2. Publicarla gratis en internet (Streamlit Community Cloud)
Así cualquiera (el profe incluido) la abre con un enlace, sin instalar nada.

1. Crea una cuenta en https://github.com (gratis) si no tienes.
2. En GitHub pulsa **New repository**, ponle un nombre (por ejemplo `sistema-experto-ia`),
   márcalo como **Public** y créalo.
3. En el repositorio nuevo pulsa **Add file → Upload files** y arrastra **el contenido** de esta carpeta
   `integrador/` (no la carpeta en sí): los `.py`, `requirements.txt`, la carpeta `ejemplos_json/`
   y la carpeta `.streamlit/` (está oculta; en Windows actívala en *Vista → Elementos ocultos*;
   si no la subes la página funciona igual, solo cambia el color). Pulsa **Commit changes**.
4. Entra a https://share.streamlit.io y elige **Continue with GitHub** (usa la misma cuenta).
5. Pulsa **Create app → Deploy a public app from GitHub**. Elige tu repositorio, rama `main`
   y en *Main file path* escribe `app_streamlit.py`. Opcional: en *App URL* elige un nombre corto.
6. Pulsa **Deploy**. La primera vez tarda 2 o 3 minutos en instalar todo. Al terminar tendrás un enlace
   `https://<nombre>.streamlit.app` para compartir.
7. Si cambias un archivo en GitHub, la página se actualiza sola en unos segundos.

Nota: si nadie la abre en varios días, Streamlit la "duerme"; al entrar aparece un botón para despertarla
(tarda ~30 s). Conviene abrirla un rato antes de presentar.

### 3. Respaldo: Gradio / Colab
- Colab: abre `Integrador_Sistema_Completo_Gradio.ipynb` y usa *Entorno de ejecución → Ejecutar todas*.
- Computadora: `pip install -r requirements_gradio.txt` y luego `python app.py` (http://127.0.0.1:7860).

## Archivos

| Archivo | Responsable | Módulo |
|---|---|---|
| `analisis.py` | Shanny | 1 y 2: carga y validación del JSON (válido / ambiguo / inválido) |
| `motor.py` | Shanny | 3 y 4: preguntas dinámicas, base de reglas (V1–V5, C1–C6, E1–E7) y motor de inferencia |
| `busquedas.py` | Leonardo | 5: BFS, DFS, UCS (Semana 6), Greedy (Semana 7) y A* (Semana 8) con tabla de iteraciones |
| `optimizacion.py` | Valeria | 5: Hill Climbing (laterales y reinicios) y algoritmo genético (opcional) |
| `comparacion.py` | Valeria | 5 y 6: gráficas, tabla comparativa y conclusión automática |
| `app_streamlit.py` | Luis | Interfaz web (Streamlit) que une todo: flujo 1 a 6, preguntas una a una |
| `app.py` | Luis | Interfaz Gradio (respaldo) |
| `ejemplos_json/` | Shanny | 18 casos de prueba (ver `ejemplos_json/CASOS.md`) |
| `pruebas_*.py` | Todos | Pruebas automáticas: cada una termina con "Todas las pruebas pasaron" |

## Pruebas
```bash
python pruebas_analisis.py
python pruebas_motor.py
python pruebas_busquedas.py
python pruebas_optimizacion.py
python pruebas_flujo.py      # recorre los casos como lo haría la interfaz (requiere gradio)
python pruebas_streamlit.py  # abre la página de Streamlit sin navegador y recorre los casos
python pruebas_profesor.py   # los 4 JSON del profesor (pruebas_profesor/): modelo, preguntas, resultados y dibujo
```

## Formatos de JSON aceptados
Listas simples, grafo ponderado, laberinto (matriz 0/1), grafo con heurística
(`tipo`, `dirigido`, `grafo`, `objetivo_heuristica`, `heuristica`) y optimización
(`tipo`, `problema`, `dominio`, `valores_objetivo`). Ejemplos de cada uno en `ejemplos_json/`.

El ejemplo del manual §4.4 (`"S": [("A", 2), ("B", 4)]`) también se acepta escrito como JSON:
`"S": [["A", 2], ["B", 4]]` se lee como grafo ponderado. Si falta `objetivo_heuristica` y un solo nodo
tiene h = 0, ese nodo se toma como objetivo de la heurística (se avisa en pantalla). Ver el caso 18.

## Greedy y A* como en clase (Semanas 7 y 8)
- **Greedy:** frontera `heapq` con `(h(n), nodo)`; `visitados` se marca al descubrir; los costos no se usan para decidir.
  Tabla: `Paso | Extrae | Padre | N(x) | h(v) | Frontera actual` (las columnas de clase más `Padre`, que pide el manual §8.2).
- **A\*:** frontera `heapq` con `(f(n), h(n), nodo)`, con f(n) = g(n) + h(n): menor f y, si empata, menor h.
  Actualiza g y padre si `nuevo_g < g(vecino)`; `procesados` evita repetir; termina al **extraer** el objetivo.
  Tabla: `Paso | Extrae | Padre | N(x) | g(v) | h(v) | f(v)=g+h | Actualización de padres | Frontera actual`.
- Ejemplo de clase en `ejemplos_json/15_grafo_clase_greedy_astar.json` (S → H): Greedy da S → B → E → H (costo 11);
  A* procesa S → B → D → A → H y da la ruta S → B → D → H (costo 9).

## Otros detalles del manual
- **Elegir algoritmos (§8.1):** el motor propone el contraste, y en el paso 4 se puede cambiar con
  "Algoritmos de contraste"; solo aparecen los compatibles con los datos. El recomendado siempre se ejecuta.
- **Criterio y métricas (§7):** se muestran en el paso 4, antes de ejecutar.
- **Memoria (§9.3, complementaria):** se mide el pico con `tracemalloc` en una segunda ejecución idéntica,
  para que la medición no infle el tiempo. Aparece como "Memoria máxima (KB)".
- **Ruta válida vs óptima (§9.3):** la conclusión dice qué algoritmo garantiza el costo óptimo con esos datos
  (UCS; A* con h(n) admisible; BFS si todos los costos son iguales) y cuáles solo encontraron una ruta válida.
- **Grafo sin costos:** con "Camino de menor costo" se ejecutan BFS, UCS (costo 1 por conexión) y DFS.
- La versión de Streamlit está fija (`streamlit==1.67.0`) para que la página publicada no cambie sola.

## Supuestos
- En Hill Climbing el peso de la arista es la evaluación local f(A,B) del estado al que se llega, no un costo acumulado g(n).
- La heurística de laberinto es la distancia Manhattan (solo con 4 movimientos y costo uniforme).
- Los vecinos se revisan en el orden del archivo; los empates en colas de prioridad favorecen al que entró primero.
