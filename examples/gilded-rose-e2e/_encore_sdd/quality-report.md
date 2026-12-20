# Calidad: antes vs. después

Medido por `encorelab quality` (python-ast + keyword-count (aprox. McCabe)). Misma vara para ambos lados.

| Métrica | Legado | Nueva versión | Cambio |
|---|---:|---:|---:|
| Archivos de código | 1 | 5 | +400.0% |
| Líneas de código | 64 | 99 | +54.7% |
| Funciones | 3 | 14 | +366.7% |
| Complejidad ciclomática total | 21 | 36 | +71.4% |
| Complejidad por función | 7.0 | 2.57 | -63.3% |
| Complejidad por 100 líneas | 32.81 | 36.36 | +10.8% |
| Líneas de test / código | 0.47 | 0.49 | +4.3% |

**Puntos calientes · Legado**

- `src/gilded_rose.js` · complejidad 21 · 64 líneas

**Puntos calientes · Nueva versión**

- `gilded_rose/rules.py` · complejidad 20 · 54 líneas
- `gilded_rose/__main__.py` · complejidad 9 · 24 líneas
- `gilded_rose/shop.py` · complejidad 4 · 9 líneas
- `gilded_rose/item.py` · complejidad 2 · 9 líneas
- `gilded_rose/__init__.py` · complejidad 1 · 3 líneas
