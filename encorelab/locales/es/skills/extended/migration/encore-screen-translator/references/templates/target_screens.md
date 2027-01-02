---
schemaVersion: 1
generatedAt: <ISO-8601>
reversa:
  version: "x.y.z"
kind: target_screens
producedBy: screen-translator
mode: literal | modernized | hybrid
sourcePlatform: <slug>
targetPlatform: <slug>
adapter: <adapters/origen__destino>
screenCount: <int>
hash: "sha256:<hash del cuerpo debajo del front-matter>"
---

# Target Screens

> Especificación ejecutable de cada pantalla del sistema nuevo, derivada del legado según el modo aprobado en `screen_modernization_decision.md`. Contenido textual preservado literalmente, salvo aprobación explícita de revisión lingüística.
> Lectura principal para el codificador. Cada sección es un contrato.

## Resumen

- **Modo aplicado**: <literal | modernizado | híbrido>
- **Pantallas generadas**: <N>
- **Adapter**: <slug>
- **Tokens consumidos**: ver `_encore_sdd/design-system/tokens.md` y `tokens-derived.md` cuando aplique
- **Golden files**: <N> en `_encore_sdd/screens/golden/` (manifest en `golden/manifest.yaml`)
- **Deviations registradas**: <N> en `screen_deviation_log.md`

> Si el legado no tiene UI (sistema batch / API / daemon), sustituir esta sección por:
> "Ninguna pantalla detectada. Agente omitido en modo `skipped`. Próximo agente: Inspector."

---

## Pantalla: <nombre-canonico>

**Origen**: `<archivo-legado>:<línea-o-parrafo>`
**Modo aplicado**: literal | modernizado
**Componentes del design-system**: [<token1>, <token2>, ...]
**Puntos de interpolación**: `{{var1}}`, `{{var2}}`
**Transiciones de salida**: [<próxima pantalla o evento>]
**¿Pantalla crítica?**: sí | no (consulta `encore-detective` cuando esté disponible)

### Especificación

> El bloque de abajo varía según el par origen→destino y el modo. Consulta `references/adapter-pairs.md` para el formato canónico de cada par. Ejemplos a continuación.

#### Ejemplo: COBOL TUI → Go CLI/TUI (literal)

```yaml
spec.kind: ansi-byte-stream
spec.normalize:
  - trim_trailing_spaces: false
  - line_endings: "\n"
spec.lines:
  - bytes: "\x1b[96m╔══════════════════════════════════════════════════╗\x1b[0m\n"
  - bytes: "\x1b[96m║                \x1b[93m▓▓▓  BANCO ATM  ▓▓▓\x1b[96m               ║\x1b[0m\n"
  - bytes: "\x1b[96m║                  \x1b[97m{{header_subtitle}}\x1b[96m                ║\x1b[0m\n"
    interpolations:
      header_subtitle:
        type: string
        max_width: 16
        source: literal "Cajero automático" | literal "Acceso al sistema"
  - bytes: "\x1b[96m╚══════════════════════════════════════════════════╝\x1b[0m\n"
spec.input_prompts:
  - kind: accept-line
    prompt_bytes: "   \x1b[96m>>\x1b[97m Seleccione una opción: \x1b[0m"
    captures: opcion
    valid: ["0", "1", "2", "3", "4", "5"]
```

#### Ejemplo: Win32/Delphi VCL → Web SPA (modernizado)

```yaml
spec.kind: component-tree
spec.states: [idle, loading, error, success]
spec.root:
  component: PageLayout
  variant: form
  children:
    - component: Header
      tokens: [color.brand-primary, typography.h1]
      content:
        text: "Registro de cliente"
    - component: Form
      submit_event: cliente.create
      children:
        - component: FormField
          name: nombre
          label: "Nombre completo"
          legacy_origin: "TForm1.edtNombre"
          validation:
            required: true
            max_length: 80
        - component: FormField
          name: cpf
          label: "CPF"
          legacy_origin: "TForm1.mskCPF"
          mask: "999.999.999-99"
          validation:
            required: true
            cpf: true
    - component: ButtonRow
      children:
        - component: Button
          variant: primary
          label: "Guardar"
          legacy_origin: "TForm1.btnGuardar"
          action: form.submit
        - component: Button
          variant: ghost
          label: "Cancelar"
          legacy_origin: "TForm1.btnCancelar"
          action: navigate.back
spec.state_messages:
  loading: "Guardando..."
  error: "{{error_message}}"
  success: "Cliente registrado con éxito."
```

#### Ejemplo: HTML legado renderizado en servidor → SPA componentizada (modernizado)

```yaml
spec.kind: route-component
spec.route: /clientes/nuevo
spec.layout: AppLayout
spec.states: [idle, loading, error, success]
spec.component:
  component: ClienteNuevoPage
  legacy_origin: "/admin/cliente_nuevo.asp"
  state:
    cliente:
      type: Cliente
      initial: empty
  children:
    - component: PageTitle
      content: "Nuevo cliente"
    - component: ClienteForm
      props:
        onSubmit: clienteService.create
        initial: $state.cliente
spec.api_changes:
  - legacy: POST /admin/cliente_nuevo.asp (form-urlencoded)
    target: POST /api/clientes (application/json)
    deviation: DEV-014
```

#### Ejemplo: Android XML → Flutter (modernizado)

```yaml
spec.kind: composable
spec.name: ClienteListScreen
spec.legacy_origin: "app/src/main/res/layout/activity_cliente_list.xml + ClienteListActivity.java"
spec.states: [idle, loading, error, success]
spec.composable: |
  Scaffold(
    appBar: AppBar(title: Text("Clientes")),
    body: Consumer<ClienteListVM>(
      builder: (ctx, vm, _) => vm.loading
        ? CircularProgressIndicator()
        : ListView.builder(
            itemCount: vm.clientes.length,
            itemBuilder: (_, i) => ClienteListTile(cliente: vm.clientes[i]),
          ),
    ),
    floatingActionButton: FloatingActionButton(
      onPressed: () => Navigator.pushNamed(ctx, '/clientes/nuevo'),
      child: Icon(Icons.add),
    ),
  )
spec.viewmodel:
  name: ClienteListVM
  legacy_origin: "ClienteListActivity.onResume"
  methods:
    - load(): llama a clienteService.listar
```

### Puntos de divergencia aceptados

- DEV-XXX: <descripción corta> (ver `screen_deviation_log.md#DEV-XXX`)

### Estados (solo modo modernizado)

| Estado | Descripción | Contenido / mensaje |
|---|---|---|
| Idle | Estado por defecto antes de cualquier acción | <contenido> |
| Loading | Operación asíncrona en curso | <spinner / skeleton> |
| Error | Falla en la operación o dato inválido | `{{error_message}}` |
| Success | Operación concluida con éxito | <mensaje de confirmación> |

> En modo literal, esta sección puede omitirse o sustituirse por "preserva los estados del legado" si el legado no tiene una disposición explícita de estados.

---

## Pantalla: <segunda-pantalla>

(repetir el bloque anterior para cada pantalla)

---

## Apéndice: trazabilidad al inventario

| Pantalla de `target_screens.md` | Origen en `_encore_sdd/ui/inventory.md` | Origen en `_encore_sdd/screens/inventory.json` |
|---|---|---|
| <pantalla 1> | <línea del inventario> | <id del inventario interno> |
| <pantalla 2> | <línea del inventario> | <id del inventario interno> |
