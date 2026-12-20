# Brief · pedidos (ciclo 1)

**Objetivo.** Migrar el cotizador y la gestión de pedidos de JavaScript a Python 3 sin cambiar el comportamiento,
para que el equipo de datos pueda mantenerlo.

**Ola 1 · eficiencia** (mismo sistema, más barato de mantener). **Ruta `shift`**: migrar conservando comportamiento,
con paridad obligatoria antes de entregar.

| Criterio | Lectura | Inclina a |
|---|---|---|
| Lógica de negocio | Valiosa y vigente | Re-ingeniería |
| Documentación | Nula | Forge primero |
| Riesgo operativo | Medio (uso diario) | Paridad obligatoria |
| Presupuesto/tiempo | Dos semanas | Sin rediseño |

**Decisión: re-ingeniería.** Métricas de éxito: paridad 100 %, cobertura ≥ 90 % de claims de comportamiento,
ninguna laguna bloqueante sin decisión. Fiscales: modo `single` (demo sin segundo LLM).
