<!-- Traducción al español de EncoreLab: este archivo fue modificado respecto del original (Apache-2.0). -->

El layout convierte la prioridad del producto en orden de lectura, agrupación, ritmo y espacio utilizable. Diagnostica el problema estructural antes de mover cajas.

---

## Modo del visitante

- **Persuade + Experience:** la composición puede ser asimétrica, fluida o intencionalmente disruptiva cuando el mundo elegido lo justifica.
- **Operate + Read:** la estructura predecible, la densidad estable y la linealidad navegable son affordances.
- **Native:** sigue [ios.md](ios.md) o [android.md](android.md) para navegación, insets, adaptación y áreas táctiles.

Preserva el mundo visual establecido. Un comando de layout cambia la estructura dentro de él; el reemplazo de identidad pertenece a [new-work.md](new-work.md).

## Dos evaluaciones aisladas

Cuando una herramienta de sub-agentes esté disponible y permitida, corre estas evaluaciones de forma independiente; en caso contrario, córrelas tú mismo en este orden.

1. **Evaluación de layout:** inspecciona estados y viewports representativos. Responde cada pregunta de abajo con evidencia renderizada o del código fuente:
   - **Orden de lectura:** Aplica la prueba de entrecerrar los ojos (squint test). Con el detalle desenfocado, ¿sigues pudiendo identificar en orden el elemento primario, el secundario y los grupos principales?
   - **Agrupación:** ¿Los elementos relacionados están cerca y los grupos distintos separados, o los contenedores están compensando una proximidad débil?
   - **Ritmo:** ¿Los intervalos ajustados y generosos crean una cadencia deliberada, o se repite un solo valor de espaciado hasta que todo pesa lo mismo?
   - **Estructura:** ¿La topología corresponde al contenido y a la tarea? ¿Las cards, columnas o secciones repetidas son realmente equivalentes, o solo un valor por defecto del framework?
   - **Densidad:** ¿La cantidad de información por región se ajusta a la frecuencia de uso, la complejidad de la decisión y el modo del visitante?
   - **Adaptación:** En estados estrechos, intermedios, anchos, con zoom y localizados, ¿qué se reordena, colapsa, hace wrap, hace scroll o permanece fijo? ¿El orden del DOM y del foco sigue coincidiendo con el orden visual?
   - **Extremos:** ¿El contenido largo, los estados vacíos, los overlays, los elementos sticky, las safe areas y las áreas táctiles pequeñas exponen fallas estructurales?
2. **Escaneo mecánico:** ejecuta:

```bash
.claude/skills/impeccable/scripts/impeccable detect --json --scope layout [target files or dirs]
```

Inspecciona también el espaciado arbitrario, el overflow, el apilamiento y el comportamiento de contenedores que el detector no puede resolver. Mantén la evidencia mecánica fuera de la primera evaluación, y luego sintetiza ambas pasadas antes de editar. Un escaneo limpio no puede demostrar jerarquía ni ritmo.

## Define la tesis espacial

Antes de editar, nombra:

- el camino principal de lectura o de tarea;
- qué va junto y qué debe separarse;
- qué elemento lidera y cuál apoya;
- la densidad y el ritmo de espaciado buscados;
- cómo cambia la estructura entre contenedores, viewports, modos de entrada y extremos de contenido.

Elige el modelo estructural más simple que exprese esas relaciones. Usa primitivas de layout según las relaciones que controlan, y nombra de forma semántica los roles reutilizables de espaciado y contenedor.

## Aplica

- Agrupa por significado. Usa la proximidad antes de agregar contenedores o decoración.
- Crea ritmo mediante un contraste deliberado entre intervalos ajustados y generosos.
- Usa una escala de espaciado documentada en lugar de valores sueltos. Una base de 4 unidades suele dar los pasos intermedios útiles que una escala solo de 8 no ofrece.
- Deja que la jerarquía siga la prioridad del producto, no los valores por defecto del framework.
- Mantén visualmente distinto el contenido distinto, sin convertir cada grupo en un componente aislado.
- Haz que el comportamiento responsivo sea estructural: reordena, colapsa, refluye o revela según lo que siga siendo importante.
- Prefiere componentes conscientes del contenedor cuando el mismo componente aparece en contextos distintos.
- Usa `gap` para el ritmo entre hermanos cuando exprese la relación de forma más directa que los márgenes de los hijos.
- Mantén utilizables las áreas táctiles aunque sus marcas visibles sean pequeñas.
- Usa la profundidad solo cuando aclare el estado o la jerarquía.
- Haz correcciones ópticas solo después de inspeccionar el resultado renderizado.

La variación no es un objetivo en sí misma. La repetición debe apoyar el reconocimiento; rómpela solo cuando cambie el contenido o la prioridad.

## Verifica

- La prueba de entrecerrar los ojos sigue revelando en orden el elemento primario, el secundario y los grupos principales.
- El camino de lectura y de tarea sigue claro en cada tamaño soportado.
- El contenido relacionado se agrupa de forma natural; el no relacionado no se confunde.
- El espaciado ajustado y el generoso crean un ritmo intencional en lugar de una repetición monótona.
- La densidad coincide con la frecuencia de uso y la complejidad del contenido.
- El texto largo, los estados vacíos, la localización, el zoom y el contenido dinámico no rompen la estructura.
- El orden de teclado, táctil y de tecnologías de asistencia coincide con el orden visual.
- El escaneo mecánico final no tiene hallazgos sin explicar.

Responde cada ítem con evidencia renderizada o del código fuente y luego vuelve a correr el escaneo. No sustituyas la verificación por un simple “sí”.

Cuando la estructura se sostenga, pasa a `/impeccable polish`.

## Parámetros de firma del modo live

Cada variante declara un parámetro grueso `density` y redacta el espaciado contra `var(--p-density, 1)`.

```json
{"id":"density","kind":"range","min":0.6,"max":1.4,"step":0.05,"default":1,"label":"Densidad"}
```

Agrega un parámetro estructural solo cuando la topología realmente se ramifique. Sigue el contrato de parámetros de [live.md](live.md).
