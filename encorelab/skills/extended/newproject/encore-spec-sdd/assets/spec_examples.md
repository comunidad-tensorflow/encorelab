# Ejemplos de Specs: Buena vs. Mala

Estos ejemplos usan la feature "Notificaciones por Correo" para ilustrar la diferencia.

---

## ❌ Spec Mala — Score: 32/100

```markdown
# Spec: Notificaciones

## Qué vamos a hacer
Implementar notificaciones por correo para los usuarios cuando pase algo importante.

## Requisitos
- El sistema debe enviar correos
- Los correos deben ser bonitos
- El usuario debe poder desactivar las notificaciones
- Debe ser rápido

## Notas técnicas
Usar SendGrid o SES. Quizás usar cola SQS.
```

### Por qué es mala:

| Problema | Impacto |
|---------|---------|
| "cuando pase algo importante" — ¿qué es importante? | El dev implementará lo que le parezca, no lo que quiere el negocio |
| "los correos deben ser bonitos" — no testeable | Ningún criterio de aceptación posible |
| "debe ser rápido" — sin número | Bug: el correo tarda 5 min, el dev piensa que está bien |
| Non-goals ausentes | Scope creep: "¿y el SMS? ¿y el push notification?" |
| Edge cases ausentes | ¿Qué pasa si el correo rebota? ¿Y si el usuario las desactivó? |
| Mezcla spec con decisión técnica (SendGrid/SES/SQS) | Acopla innecesariamente el "qué" al "cómo" |
| Ningún ID de requisito | Imposible rastrear qué requisito implementó un PR |

---

## ✅ Spec Buena — Score: 87/100

```markdown
# Spec: Notificaciones por Correo — Actividades de la Cuenta

**Versión:** 1.0 | **Estado:** Aprobada | **Fecha:** 2025-01-15

## 1. Resumen
Enviar notificaciones transaccionales por correo a los usuarios cuando ocurran eventos
relevantes de la cuenta, con control granular de las preferencias de notificación.

## 2. Contexto y Motivación
**Problema:** Los usuarios pierden acciones importantes (ej: nuevo comentario, pago procesado)
porque solo se enteran al entrar a la app. Resultado: compromiso tardío y abandono de tareas.
**Evidencia:** El 68% de los usuarios inactivos citó "no sabía que había algo esperando"
en la encuesta de churn de dic/2024.
**Por qué ahora:** Plataforma de correo contratada (SendGrid), integración viable en 1 sprint.

## 3. Goals
- [ ] G-01: Los usuarios reciben el correo en < 2 min tras el evento disparador
- [ ] G-02: Tasa de apertura ≥ 25% (benchmark: 21% en el sector)
- [ ] G-03: El 100% de los usuarios logra desactivar las notificaciones en ≤ 3 clics

## 4. Non-Goals
- NG-01: Notificaciones push (mobile) — versión futura
- NG-02: Notificaciones por SMS — fuera del roadmap 2025
- NG-03: Correos de marketing / newsletter — alcance del equipo de Growth
- NG-04: Soporte para múltiples direcciones de correo por usuario

## 5. Usuarios
**Primario:** Usuario con cuenta activa, cualquier plan.
**Jornada actual:** El usuario necesita entrar a la app para ver si hay novedades.
**Jornada futura:** El usuario recibe un correo con el resumen del evento y un enlace directo a la acción.

## 6. Requisitos Funcionales

| ID | Requisito | Prioridad | Criterio de Aceptación |
|----|-----------|-----------|-------------------|
| RF-01 | El sistema debe enviar un correo cuando se agregue un comentario a un ítem del usuario | Must | Correo recibido en < 2 min en el 95% de los casos (prueba con 100 envíos) |
| RF-02 | El sistema debe enviar un correo cuando se procese un pago (éxito o falla) | Must | Correo recibido en < 2 min; incluye monto, fecha y estado |
| RF-03 | El usuario debe poder desactivar cada tipo de notificación individualmente en Configuración > Notificaciones | Must | El toggle persiste tras logout/login; no se envía correo del tipo desactivado |
| RF-04 | El sistema debe incluir un enlace de "cancelar todas las notificaciones" en el pie de todo correo | Must | El enlace funciona sin login; redirige a la página de confirmación |
| RF-05 | El sistema debe agrupar notificaciones del mismo tipo en un digest diario cuando haya > 5 eventos en 1h | Should | El usuario recibe 1 correo con la lista de los 5+ eventos, no 5+ correos separados |

### Flujo Principal (RF-01)
1. El usuario B comenta en el ítem X del usuario A
2. El sistema detecta el evento `comment.created`
3. El sistema verifica si el usuario A tiene RF-01 activado (por defecto: activo)
4. El sistema envía un correo al usuario A con: nombre de quien comentó, fragmento del comentario (máx. 200 chars), enlace directo al ítem
5. Resultado: el usuario A recibe el correo en < 2 min

## 7. Requisitos No Funcionales
| ID | Requisito | Target |
|----|-----------|--------|
| RNF-01 | Latencia de envío | P95 < 2min tras el evento |
| RNF-02 | Tasa de entrega | ≥ 98% (excluyendo rebotes permanentes) |
| RNF-03 | Seguridad | Enlaces de unsubscribe con token único y firmado |

## 11. Edge Cases

| ID | Escenario | Trigger | Comportamiento |
|----|---------|---------|---------------|
| EC-01 | Correo inválido/rebote permanente | SendGrid devuelve hard bounce | Desactivar envíos a ese correo; notificar al usuario in-app |
| EC-02 | El usuario desactivó las notificaciones | `user.notifications.comments = false` | No envía; no registra error |
| EC-03 | SendGrid no disponible | Timeout o error 5xx | Retry con backoff: 1min, 5min, 30min. Tras 3 fallas: registrar y alertar al equipo |
| EC-04 | El usuario eliminó su cuenta antes del envío | User ID no encontrado en la cola | Descartar silenciosamente; registrar para auditoría |
| EC-05 | El mismo evento se dispara 2 veces | Bug de duplicidad | Deduplicar por event_id con TTL de 1h |

## 14. Open Questions
| # | Pregunta | Impacto | Plazo |
|---|---------|---------|-------|
| OQ-01 | ⚠️ ABIERTO: Digest diario (RF-05) — ¿a qué hora se envía? ¿Zona horaria del usuario o UTC? | Medio | 20/01 |
```

### Por qué es buena:

| Punto fuerte | Beneficio |
|------------|-----------|
| Cada requisito tiene ID, prioridad y criterio de aceptación | QA escribe los tests directo desde la tabla |
| Non-goals explícitos (4 ítems) | El equipo sabe exactamente qué rechazar |
| Los edge cases cubren fallas externas | El dev implementa el retry sin necesidad de preguntar |
| Métricas numéricas (< 2min, ≥ 25%) | El éxito es verificable |
| Open Question señalada con `⚠️ ABIERTO:` | Ambigüedad visible, no silenciosa |
| Flujo principal paso a paso | El LLM implementa sin suposiciones |

---

## 🔶 Spec Media — Score: 63/100

```markdown
# Spec: Login con Google

## Objetivo
Permitir que los usuarios inicien sesión usando su cuenta de Google.

## Requisitos
- RF-01: Agregar el botón "Entrar con Google" en la pantalla de login
- RF-02: El usuario debe ser redirigido al OAuth de Google
- RF-03: Tras la autenticación, crear la sesión del usuario
- RF-04: Si el correo ya existe en el sistema, iniciar sesión en la cuenta existente
- RF-05: Si el correo no existe, crear una cuenta nueva automáticamente

## Fuera del alcance
- Login con Facebook/Apple por ahora

## Edge Cases
- ¿Y si el usuario cancela el flujo OAuth?
- ¿Y si Google está caído?
```

### Lo que está bien:
- Requisitos numerados ✅
- Non-goals presentes ✅
- Edge cases identificados (pero sin respuesta) ⚠️

### Lo que falta (-37 puntos):
- Edge cases sin comportamiento definido — "¿y si?" sin respuesta (-10)
- Ningún criterio de aceptación en los requisitos (-7)
- Sección de seguridad ausente (datos OAuth, tokens) (-8)
- Sin métricas de éxito (-7)
- RF-03 "crear sesión" — ¿por cuánto tiempo? ¿Con qué datos? (-5)
