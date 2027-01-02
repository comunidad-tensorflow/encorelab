# Spec: Avisos por correo

**Versión:** 1.0 | **Estado:** Aprobada | **Fecha:** 2026-01-15

## 1. Resumen
Enviar un correo al usuario cuando alguien comenta uno de sus documentos, con una preferencia para apagarlo.

## 2. Contexto y Motivación
**Problema:** los usuarios se enteran de los comentarios solo cuando vuelven a entrar a la aplicación.
**Evidencia:** el 68% de los usuarios inactivos dijo en la encuesta que no sabía que tenía un comentario.

## 3. Goals (Objetivos)
- [ ] G-01: el correo llega en < 2 min después del comentario
- [ ] G-02: tasa de apertura ≥ 25%

## 4. Non-Goals (Fuera del Alcance)
- NG-01: avisos en el teléfono, que quedan para otra versión
- NG-02: avisos por SMS, fuera del plan de este año
- NG-03: correos de publicidad, que son del equipo de ventas

## 5. Usuarios y Personas
**Primario:** una persona con cuenta activa, en cualquier plan, que comparte documentos con su equipo.

## 6. Requisitos Funcionales

### 6.1 Requisitos Principales

| ID | Requisito | Prioridad | Criterio de Aceptación |
|----|-----------|-----------|------------------------|
| RF-01 | El sistema debe enviar un correo cuando se agrega un comentario | Must | Correo recibido en < 2 min en 95 de 100 pruebas |
| RF-02 | El sistema debe incluir en el correo un enlace al documento | Must | El enlace abre el documento correcto |
| RF-03 | El usuario debe poder apagar los avisos | Must | Con los avisos apagados no llega ningún correo |
| RF-04 | El sistema debe juntar en un correo los comentarios de una misma hora | Should | 5 comentarios en 1 h dan 1 correo |
| RF-05 | El usuario debe poder elegir la hora del resumen | Could | El resumen llega a la hora elegida |

### 6.2 Flujo Principal (Happy Path)
1. El usuario B comenta un documento del usuario A
2. El sistema guarda el comentario y revisa la preferencia del usuario A
3. El sistema envía el correo
4. El usuario A abre el enlace y ve el comentario

## 7. Requisitos No Funcionales
| ID | Requisito | Valor objetivo |
|----|-----------|----------------|
| RNF-01 | Tiempo de envío | P95 < 2 min |

## 10. Integraciones y Dependencias
| Dependencia | Tipo | Impacto si no está disponible |
|-------------|------|-------------------------------|
| Servicio de correo | Obligatoria | Los correos esperan en la cola |

## 11. Edge Cases y Manejo de Errores
| Escenario | Trigger | Comportamiento esperado |
|-----------|---------|-------------------------|
| EC-01: dirección que rebota | El servicio devuelve un rebote | Se apagan los avisos y se muestra un mensaje en la aplicación |
| EC-02: servicio indisponible | El servicio no responde en 30 s | Se intenta de nuevo a los 5 min y a la hora |
| EC-03: comentario borrado | Se borra antes del envío | No se envía el correo |
| EC-04: el mismo evento dos veces | Un error de la cola | Se envía un solo correo |

## 13. Plan de Rollout
- **Estrategia:** primero el 10% de las cuentas
- **Cómo revertir:** apagar la opción

## 14. Open Questions
| # | Pregunta | Impacto |
|---|----------|---------|
| OQ-01 | ⚠️ ABIERTO: ¿el resumen usa la hora del usuario o la del servidor? | Medio |
