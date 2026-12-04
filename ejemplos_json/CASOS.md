# Casos de prueba (manual §10)

Cada archivo dice qué prueba cubre y qué debe pasar. Los resultados de `analizar_json()` se verifican con `python pruebas_analisis.py`.

| Archivo | Prueba del manual | Inicio / objetivo sugeridos | Resultado esperado |
| --- | --- | --- | --- |
| 01_grafo_sin_costos.json | Grafo sin costos, no dirigido | A / H | Válido; con "Camino de menor costo" ejecuta BFS, UCS (costo 1 avisado) y DFS; BFS y UCS dan costo 3 |
| 02_arbol_sin_costos.json | Árbol | A / G | Válido; se detecta árbol (7 nodos, 6 aristas) |
| 03_grafo_ponderado.json | Grafo ponderado y grafo para Hill Climbing | A / H | Válido; UCS da A→C→E→H (costo 8) y BFS puede dar otra ruta con más costo |
| 04_grafo_dirigido_ciclo.json | Grafo dirigido con ciclo | A / E | Válido; dirigido declarado; ciclo A→B→C→A sin bucle infinito |
| 05_laberinto_con_salida.json | Laberinto con salida | (0,0) / (4,5) | Válido; hay camino |
| 06_laberinto_sin_salida.json | Laberinto sin salida | (0,0) / (0,4) | Válido; los algoritmos deben reportar "Sin camino" |
| 07_grafo_heuristica.json | Grafo con heurística para un destino | A / H | Válido; h(n) admisible hacia H; Greedy toma A→C→F→H (costo 12) y A* A→C→E→H (costo 8) |
| 15_grafo_clase_greedy_astar.json | Ejemplo de clase Semana 7 (Greedy) y Semana 8 (A*), dirigido | S / H | Válido; Greedy orden S→B→E→H, ruta S→B→E→H (costo 11); A* orden S→B→D→A→H, ruta S→B→D→H (costo 9) |
| 08_grafo_direccion_ambigua.json | Dirección ambigua | A / F | Ambiguo; se pregunta si es dirigido |
| 14_grafo_hill_climbing.json | Grafo para Hill Climbing (maximizar) | A / H | Válido; HC simple se detiene en la meseta de C (C→D vale lo mismo); con laterales cruza a D y llega a H |
| 16_arbol_ponderado_hill_climbing.json | Árbol no dirigido para Hill Climbing (maximizar) | A / G | Válido; árbol. HC simple se queda en el óptimo local C (valor 5); con laterales y reinicios llega a G (valor 7) |
| 17_arbol_dirigido_hill_climbing.json | Árbol dirigido para Hill Climbing (maximizar) | A / G | Válido; árbol con raíz A. HC simple se queda en C (valor 5); con reinicios llega a G (valor 7) |
| 18_grafo_manual_pares_heuristica.json | Ejemplo del manual §4.4 escrito como JSON (listas de pares [vecino, costo]) | S / H | Ambiguo (no es error: el manual no dice si las listas son dirigidas, así que se pregunta y se continúa). Objetivo de h(n) = H (único h = 0). Dirigido: A* y UCS costo 9, Greedy costo 11 |
| 09_optimizacion_ag.json | Optimización (opcional, AG) | — | Válido; 11 soluciones posibles |
| 10_invalido_json_mal_formado.json | Archivo defectuoso | — | Inválido: falta una coma en la línea 4 |
| 11_invalido_vecino_inexistente.json | Archivo defectuoso | — | Inválido: vecino Z no existe y costo "cinco" |
| 12_invalido_costo_negativo.json | Archivo defectuoso | — | Inválido: costo negativo en A→C |
| 13_invalido_laberinto_irregular.json | Archivo defectuoso | — | Inválido: fila 1 corta y celda con valor 2 |

El caso "objetivo inexistente" se prueba en la interfaz: los menús solo ofrecen nodos del archivo, y en laberinto se rechaza una coordenada fuera de rango o sobre una pared.

## Archivos del profesor (carpeta `pruebas_profesor/`, se revisan con `python pruebas_profesor.py`)

| Archivo | Modelo detectado | Preguntas | Resultado verificado (con networkx / a mano) |
| --- | --- | --- | --- |
| prueba1.json | Grafo sin costos, no dirigido, 18 nodos, 31 aristas | P2, inicio, objetivo | A→R: BFS 9 pasos (mínimo); DFS 12 pasos |
| prueba2.json | Grafo ponderado, no dirigido, 18 nodos, 31 aristas | P2, inicio, objetivo (+R4 si "menor costo") | A→R: UCS costo 52 (óptimo); BFS costo 62; DFS costo 66 |
| prueba4.json | Laberinto 10 x 10, 60 celdas libres, Manhattan | P2, inicio, objetivo, movimientos, costo | (0,0)→(9,9) con 4 mov.: BFS/UCS/A* 24 pasos (óptimo); Greedy 28 |
| prueba5.json | Grafo con heurística (pares [vecino, costo]), 24 nodos, h hacia Z admisible | P3 (sugiere "dirigido": ninguna conexión tiene regreso), P2, inicio, objetivo | S→Z dirigido: A* y UCS costo 26 (óptimo, S→C→G→J→M→Q→U→Z); Greedy 34; BFS/DFS 33 |
