# Spec Template — RFC Pragmático

> Instrucciones de uso: sustituye todo texto entre `[corchetes]` por el contenido real.
> Elimina las instrucciones en cursiva al terminar.
> Marca los ítems abiertos con `⚠️ ABIERTO:` para no olvidar resolverlos.

---

# Spec: [Nombre de la Feature]

**Versión:** 1.0
**Estado:** Borrador | En Revisión | Aprobada | Implementada
**Autor:** [Nombre]
**Fecha:** [YYYY-MM-DD]
**Reviewers:** [Nombres o "N/A"]

---

## 1. Resumen

> *1–3 frases. ¿Qué es esta feature y por qué existe? Léelo y entiende el objetivo de inmediato.*

[Descripción concisa de la feature y su propósito.]

---

## 2. Contexto y Motivación

> *¿Por qué la construimos ahora? ¿Qué problema u oportunidad motivó la decisión?*

**Problema:**
[Describe el problema que existe hoy. Sé específico — incluye ejemplos reales si es posible.]

**Evidencias:**
[Datos, feedbacks, métricas u observaciones que justifican la prioridad.]

**Por qué ahora:**
[Qué cambió que lo vuelve urgente u oportuno.]

---

## 3. Goals (Objetivos)

> *¿Qué debe entregar esta feature para considerarse un éxito?*
> *Cada goal debe ser verificable — si no puedes medirlo, reformúlalo.*

- [ ] G-01: [Objetivo 1]
- [ ] G-02: [Objetivo 2]
- [ ] G-03: [Objetivo 3]

**Métricas de éxito:**
| Métrica | Baseline actual | Target | Plazo |
|---------|---------------|--------|-------|
| [Ej: Tasa de conversión] | [X%] | [Y%] | [fecha] |

---

## 4. Non-Goals (Fuera del Alcance)

> *Lo explícito es mejor que lo implícito. Di lo que NO se hará en esta versión.*
> *Esto previene el scope creep y alinea expectativas.*

- NG-01: [Lo que no se hará]
- NG-02: [Lo que no se hará]
- NG-03: [Versiones futuras podrían incluir X, pero no ahora]

---

## 5. Usuarios y Personas

> *¿Quién va a usar esto? ¿Cuál es su contexto?*

**Usuario primario:** [Descripción — ej: "Usuario con sesión iniciada y plan Pro, familiarizado con la plataforma"]
**Usuario secundario:** [Si lo hay — ej: "Admin que configura los permisos"]

**Jornada actual (sin la feature):**
[Describe en 2–4 pasos lo que el usuario hace hoy para resolver el mismo problema, o por qué no puede.]

**Jornada futura (con la feature):**
[Describe en 2–4 pasos lo que hará el usuario con la feature lista.]

---

## 6. Requisitos Funcionales

> *El corazón de la spec. Cada requisito debe ser: atómico, testeable y sin ambigüedad.*
> *Formato: RF-XX — [El sistema / usuario] debe [verbo concreto] [complemento].*

### 6.1 Requisitos Principales

| ID | Requisito | Prioridad | Criterio de Aceptación |
|----|-----------|-----------|-------------------|
| RF-01 | [El sistema debe...] | Must | [Cómo probar que esto funciona] |
| RF-02 | [El usuario debe poder...] | Must | [Condición verificable] |
| RF-03 | [El sistema debe...] | Should | [Condición verificable] |
| RF-04 | [El sistema debe...] | Could | [Condición verificable] |

> Prioridades: **Must** (obligatorio en el MVP) / **Should** (importante, pero negociable) / **Could** (nice-to-have)

### 6.2 Flujo Principal (Happy Path)

> *Describe el flujo más común, paso a paso.*

1. El usuario [acción 1]
2. El sistema [respuesta 1]
3. El usuario [acción 2]
4. El sistema [respuesta 2]
5. Resultado: [estado final]

### 6.3 Flujos Alternativos

> *Variaciones del flujo principal que también deben funcionar.*

**Flujo Alternativo A — [Nombre]:**
1. [Paso que diverge del flujo principal]
2. [Comportamiento específico]

---

## 7. Requisitos No Funcionales

| ID | Requisito | Valor objetivo | Observación |
|----|-----------|-----------|------------|
| RNF-01 | Performance | [ej: P95 < 300ms] | [contexto] |
| RNF-02 | Disponibilidad | [ej: 99,9% uptime] | [contexto] |
| RNF-03 | Seguridad | [ej: autenticación obligatoria] | [contexto] |
| RNF-04 | Accesibilidad | [ej: WCAG 2.1 AA] | [contexto] |

---

## 8. Diseño e Interfaz

> *Describe el comportamiento de la UI/UX, no lo visual. Se pueden referenciar wireframes.*

**Componentes afectados:** [Lista de pantallas, componentes o endpoints tocados]

**Comportamiento esperado:**
[Describe lo que el usuario ve y cómo responden los elementos a las acciones.]

**Estados de la UI:**
- Estado vacío: [qué mostrar cuando no hay datos]
- Estado de carga: [qué mostrar mientras se procesa]
- Estado de error: [qué mostrar en caso de falla]
- Estado de éxito: [qué mostrar tras completar]

---

## 9. Modelo de Datos

> *Solo si la feature crea o modifica datos persistidos.*

**Entidades nuevas o modificadas:**

```
[NombreEntidad] {
  campo_1: tipo        // descripción
  campo_2: tipo        // descripción
}
```

**Migraciones necesarias:** [Sí / No — si es sí, describe el impacto]

---

## 10. Integraciones y Dependencias

| Dependencia | Tipo | Impacto si no está disponible |
|-------------|------|------------------------|
| [API externa / Servicio / Biblioteca] | [Obligatoria / Opcional] | [Comportamiento de fallback] |

---

## 11. Edge Cases y Manejo de Errores

> *Esta sección es donde las specs suelen fallar. Piensa en los casos difíciles.*

| Escenario | Trigger | Comportamiento esperado |
|---------|---------|----------------------|
| EC-01: [Nombre del edge case] | [Qué causa este escenario] | [Qué debe hacer el sistema] |
| EC-02: [Input inválido] | [Condición] | [Mensaje de error / fallback] |
| EC-03: [Timeout / falla externa] | [Condición] | [Retry / degradación / error claro] |
| EC-04: [Límite de rate/cuota alcanzado] | [Condición] | [Comportamiento] |

---

## 12. Seguridad y Privacidad

- **Autenticación:** [¿Quién puede acceder a esta feature?]
- **Autorización:** [¿Qué permisos se necesitan?]
- **Datos sensibles:** [¿La feature procesa PII, datos financieros o confidenciales? ¿Cómo se protegen?]
- **Auditoría:** [¿Se necesita un log de auditoría? ¿Qué debe registrarse?]

---

## 13. Plan de Rollout

- **Estrategia:** [Big bang / Feature flag / Rollout gradual / Canario]
- **Cómo revertir (rollback):** [Pasos para deshacer si algo sale mal]
- **Monitoreo post-deploy:** [Qué observar en las primeras 24–48h]

---

## 14. Open Questions

> *Dudas aún no resueltas que pueden impactar el diseño. Cada ítem debe tener un responsable y un plazo.*

| # | Pregunta | Impacto | Responsable | Plazo |
|---|---------|---------|------|-------|
| OQ-01 | [Pregunta abierta] | [Alto/Medio/Bajo] | [Nombre] | [fecha] |

---

## 15. Decisiones Tomadas (Decision Log)

> *Registra las decisiones importantes y su fundamento — útil para futuras revisiones.*

| Decisión | Alternativas consideradas | Fundamento |
|---------|--------------------------|---------|
| [Qué se decidió] | [Qué se descartó] | [Por qué esta opción] |

---

## Apéndice

### Referencias
- [Enlaces a docs, tickets, diseños, investigaciones relacionadas]

### Historial de Revisiones
| Versión | Fecha | Autor | Cambios |
|--------|------|-------|---------|
| 1.0 | [fecha] | [autor] | Creación inicial |
