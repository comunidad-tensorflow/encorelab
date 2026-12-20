# Seguridad del legado · ronda de El Sereno

> Escrito por `encore-sereno`. El legado no se toca: cada riesgo se vuelve requisito de la versión nueva.

**Resumen.** El escaneo determinista no encontró secretos ni funciones peligrosas (0 hallazgos,
`escaneo-legado.md`). El riesgo real es de **control de acceso**: cualquier texto en `approved_by` libera un pedido
sobre 1.000.000 CLP. Además se procesa el RUT, un dato personal.

| ID | Severidad | Riesgo | Dónde | Cómo se repara en la versión nueva |
|---|---|---|---|---|
| SR-1 | alta | Aprobación sin verificar quién aprueba (OWASP A01, control de acceso) | `legacy/src/orders/orders.js:30-31` · C-orders-008 | Validar `approved_by` contra una lista de aprobadores autorizados; mientras la persona no la defina, conservar el comportamiento (paridad) y dejarlo como 🔴 bloqueante para producción |
| SR-2 | media | Entrada JSON sin límite de tamaño ni esquema (OWASP A03/A04) | `legacy/cli.js:18-19` | Limitar el tamaño de la entrada y validar campos antes de procesar |
| SR-3 | baja | RUT en las respuestas y errores (dato personal) | C-orders-004 | No registrar el RUT completo en logs ni mensajes de error |

## Requisitos de seguridad para la versión nueva

1. Consultas y entradas validadas antes de usarse; errores sin datos personales.
2. Sin secretos en el código; configuración por variables de entorno si llega a haberla.
3. SR-1 queda abierto como cacho bloqueante para producción hasta que el negocio diga quién aprueba.
