# Casos de prueba (manual §10)

Cada archivo dice qué prueba cubre y qué debe pasar. Los resultados de `analizar_json()` se verifican con `python pruebas_analisis.py`.

| Archivo | Prueba del manual | Inicio / objetivo sugeridos | Resultado esperado |
| --- | --- | --- | --- |
| 01_grafo_sin_costos.json | Grafo sin costos, no dirigido | A / H | Válido; BFS y DFS; UCS con costo 1 avisado |
| 02_arbol_sin_costos.json | Árbol | A / G | Válido; se detecta árbol (7 nodos, 6 aristas) |
| 03_grafo_ponderado.json | Grafo ponderado y grafo para Hill Climbing | A / H | Válido; UCS da A→C→E→H (costo 8) y BFS puede dar otra ruta con más costo |
| 04_grafo_dirigido_ciclo.json | Grafo dirigido con ciclo | A / E | Válido; dirigido declarado; ciclo A→B→C→A sin bucle infinito |
| 05_laberinto_con_salida.json | Laberinto con salida | (0,0) / (4,5) | Válido; hay camino |
| 06_laberinto_sin_salida.json | Laberinto sin salida | (0,0) / (0,4) | Válido; los algoritmos deben reportar "Sin camino" |
| 07_grafo_heuristica.json | Grafo con heurística para un destino | A / H | Válido; h(n) admisible hacia H; Greedy toma A→C→F→H (costo 12) y A* A→C→E→H (costo 8) |
| 15_grafo_clase_greedy_astar.json | Ejemplo de clase Semana 7 (Greedy) y Semana 8 (A*), dirigido | S / H | Válido; Greedy orden S→B→E→H, ruta S→B→E→H (costo 11); A* orden S→B→D→A→H, ruta S→B→D→H (costo 9) |
| 08_grafo_direccion_ambigua.json | Dirección ambigua | A / F | Ambiguo; se pregunta si es dirigido |
| 14_grafo_hill_climbing.json | Grafo para Hill Climbing (maximizar) | A / H | Válido; HC simple se detiene en la meseta de C (C→D vale lo mismo); con laterales cruza a D y llega a H |
| 09_optimizacion_ag.json | Optimización (opcional, AG) | — | Válido; 11 soluciones posibles |
| 10_invalido_json_mal_formado.json | Archivo defectuoso | — | Inválido: falta una coma en la línea 4 |
| 11_invalido_vecino_inexistente.json | Archivo defectuoso | — | Inválido: vecino Z no existe y costo "cinco" |
| 12_invalido_costo_negativo.json | Archivo defectuoso | — | Inválido: costo negativo en A→C |
| 13_invalido_laberinto_irregular.json | Archivo defectuoso | — | Inválido: fila 1 corta y celda con valor 2 |

El caso "objetivo inexistente" se prueba en la interfaz: los menús solo ofrecen nodos del archivo, y en laberinto se rechaza una coordenada fuera de rango o sobre una pared.
