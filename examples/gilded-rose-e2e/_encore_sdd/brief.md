# Brief · Gilded Rose (ciclo 1)

**Objetivo.** Migrar el inventario de Gilded Rose de JavaScript a Python 3 sin cambiar su comportamiento, para que
el equipo pueda mantenerlo y luego agregar los artículos *Conjured* con seguridad.

**Ola 1 · eficiencia.** Mismo sistema, más barato de mantener. **Ruta `shift`** con paridad obligatoria.

| Criterio | Lectura | Inclina a |
|---|---|---|
| Lógica de negocio | Probada, pero enredada | Re-ingeniería |
| Documentación | Requisitos de 2006 (en `inputs/`); el código manda | Forge primero |
| Riesgo operativo | Medio: la calidad fija el precio | Paridad obligatoria |
| Presupuesto/tiempo | Una semana | Mejoras al ciclo 2 |

**Decisión: re-ingeniería.** Métricas: paridad 100 %, menor complejidad por función, 0 lagunas bloqueantes sin
decisión. **Fiscales duales**: Claude (crítico) + Codex (cruzado y optimizador), muestra de 20 claims. TDD activado.

**No se hará en este ciclo:** Conjured (va al ciclo 2). **Restricción:** la clase `Item` no se modifica.

---

# Brief · ciclo 2 (encore)

**Objetivo.** Agregar *Conjured* (degrada el doble que un normal) a la versión Python sin romper nada. **Ola 2**
(mejor calidad), ruta `rebuild` reutilizando el Forge del ciclo 1 (`reuse_forge`): las claims se re-verifican y se
salta a arquitectura. Decisión del usuario: se reconoce por el prefijo "Conjured" del nombre.
