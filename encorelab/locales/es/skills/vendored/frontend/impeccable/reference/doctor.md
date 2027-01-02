<!-- Traducción al español de EncoreLab: este archivo fue modificado respecto del original (Apache-2.0). -->

Informa y repara el desfase entre los artefactos de Impeccable de este proyecto y lo que lee la versión instalada: PRODUCT.md, DESIGN.md y su sidecar `.impeccable/design.json`, `.impeccable/config.json`, los surface briefs persistidos y el design hook.

Esto es mantenimiento, no diseño. No rediseñes nada, no abras archivos fuera de los que nombra el informe y no ejecutes ningún otro comando como efecto secundario.

## Qué le corresponde y qué no

Tres tipos de desfase viajan bajo el rótulo "desactualizado". Mantenlos separados:

- **Versión de la herramienta.** La skill instalada es más antigua que la publicada. `impeccable context` lo informa al arrancar como `UPDATE_AVAILABLE` y `npx impeccable update` lo corrige. No es trabajo de este comando.
- **Desfase de schema.** Un artefacto fue escrito por una versión anterior de Impeccable: campos que nada lee, campos que ahora se esperan, archivos en ubicaciones retiradas. Es mecánico, y este comando repara la mayor parte.
- **Desfase de verdad.** El código avanzó y el documento ya no lo describe. Ninguna comparación de archivos lo resuelve. `document` es dueño de DESIGN.md, `init` es dueño de PRODUCT.md, y el trabajo de este comando es entregarles una brecha concreta en lugar de una sospecha vaga.

## Paso 1: Ejecuta la pasada

```
.claude/skills/impeccable/scripts/impeccable doctor --json
```

Agrega `--target <path>` cuando el usuario haya nombrado un workspace, archivo o ruta en un monorepo. Sin él, el informe describe la raíz del repo, y en un monorepo ese suele ser el proyecto equivocado.

La salida trae `findings` (cada uno con `id`, `artifact`, `path`, `severity`, `summary`, `fix`) y, en un monorepo, `workspaces` con la resolución de producto y de diseño de cada app. `ruleRegistryAvailable: false` significa que los ids de reglas ignoradas no se pudieron validar; dilo en lugar de insinuar que esa lista está limpia.

Un array `findings` vacío es el buen resultado. Dilo en una línea y detente.

## Paso 2: Actúa según la severidad

La severidad dice qué debe ocurrir, no qué tan grave es.

- **`auto`** no conlleva ninguna decisión. Ejecuta `.claude/skills/impeccable/scripts/impeccable doctor --fix` una vez para aplicarlos, y luego informa en una línea qué movió. No pidas permiso antes ni preguntes por ellos después.
- **`mention`** requiere que el usuario lo sepa, pero que no decida nada ahora. Enuncia cada uno en una frase con su corrección ofrecida.
- **`route`** requiere un comando específico. Nombra el comando y la brecha que cerraría. Ejecútalo solo si el usuario lo pide en este turno; `init` y `document` son conversaciones, no reparaciones que se hacen sin supervisión.

Informa los tres grupos en una sola pasada. Los hallazgos no son errores y el comando no falla por ellos.

## Paso 3: Los campos deprecados son vinculantes

Un hallazgo que informa un campo deprecado (`## Register` es el actual) no es una nota de estilo. Trata ese campo como ausente para toda decisión a partir de ahora, sea cual sea su valor, y ofrece eliminar la sección. Conservarlo "por si acaso" es la forma en que un eje retirado sigue dirigiendo la salida actual.

## Paso 4: No exageres con el desfase de verdad

`design-md-drift` cuenta los commits a los directorios de código visual desde la última edición de DESIGN.md. Un conteo de commits no es una contradicción. Informa el número, di qué mide y, si el usuario quiere saber si el documento realmente está equivocado, lee DESIGN.md contra los tokens y componentes actuales y responde a partir de eso. Nunca afirmes que DESIGN.md está obsoleto porque el número sea grande.

La misma contención aplica a `workspace-context-inherited`. La herencia es un comportamiento diseñado. Si un único registro de producto describe con veracidad varias apps es una pregunta para el usuario, no un defecto por corregir.

## Notas sobre monorepos

- `workspace-platform-native-evidence` es el hallazgo que más importa aquí: un workspace que tiene archivos de build nativos pero hereda un registro raíz que resuelve a web recibe guía web durante toda su vida y nunca carga [ios.md](ios.md) ni [android.md](android.md). La reparación es un PRODUCT.md hijo en ese workspace, porque un registro heredado no puede contener dos plataformas.
- `config-project-roots-match-nothing` significa que todos los globs de `projectRoots` fallaron, así que la raíz del repo está sustituyendo silenciosamente al proyecto activo. La causa habitual es un directorio de workspace renombrado. Informa los patrones y pregunta a qué directorios deberían apuntar.
- `config-invalid-build-path` y `config-build-path-unset` conciernen a una misma clave, `buildPath` en `.impeccable/config.json` (o en el `.impeccable/config.local.json` ignorado por git, que prevalece para ese desarrollador). Contiene `comp` o `code` y define si las nuevas superficies Persuade y Experience se construyen a partir de un comp generado o directamente en código; las superficies Operate y Read se guían por código sea cual sea su valor. Un valor no leído no recurre al camino opuesto, así que un proyecto que quería `code` ha estado construyendo guiado por comp; informa el valor exacto. El hallazgo de "sin definir" se dispara solo cuando un proyecto ha hecho trabajo de dirección y nunca registró una preferencia, y la oferta corresponde ahí solo cuando existe generación de imágenes en tu conjunto de herramientas. Sin generación de imágenes no hay nada que elegir ni nada que decir.
- Usa la tabla `workspaces` para mostrar al usuario qué apps tienen su propio contexto, cuáles heredan y cuáles no tienen ninguno, antes de proponer cualquier cambio.

## Desactivar la verificación de arranque

`impeccable context` informa el subconjunto barato de estos hallazgos al iniciar la sesión, limitado a una vez por semana por proyecto. Define `"stalenessCheck": false` en `.impeccable/config.json` para silenciarlo, o `IMPECCABLE_NO_STALENESS_CHECK=1` para una sola sesión. Este comando sigue funcionando con la verificación desactivada, y esa es la combinación que conviene sugerir a un usuario que quiere el informe solo cuando lo pide.
