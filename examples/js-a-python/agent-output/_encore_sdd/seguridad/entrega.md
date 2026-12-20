# Seguridad del código nuevo · control de El Sereno

> Escrito por `encore-sereno`. `encorelab security --target`: 0 hallazgos críticos o altos en `_encore_next/`.

| Riesgo del legado | Estado en la versión nueva | Evidencia |
|---|---|---|
| SR-1 aprobación sin verificar | **Pendiente** (decisión del negocio): se conserva por paridad y bloquea producción | `target/shop/orders.py:50` · C-orders-008 |
| SR-2 entrada sin límite | Pendiente: recomendado para el siguiente encore | `target/shop/__main__.py:24` |
| SR-3 RUT en errores | Resuelto: el error es `invalid customer rut`, sin el valor | C-orders-004 |

**Recomendaciones para producción:** definir aprobadores (SR-1), limitar la entrada (SR-2) y agregar
`encorelab security --target` al CI.
