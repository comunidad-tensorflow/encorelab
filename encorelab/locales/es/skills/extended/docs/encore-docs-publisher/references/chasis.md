# Chasis común de las páginas

Todas las páginas del mini-sitio tienen la misma estructura. El paquete no trae plantillas HTML: cada agente del equipo arma
su página a partir de este esqueleto.

```html
<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="encore-category" content="<!-- REVERSA_CATEGORY -->">
  <meta name="encore-producer-agent" content="<!-- REVERSA_PRODUCER_AGENT -->">
  <meta name="encore-template" content="<!-- REVERSA_TEMPLATE -->">
  <meta name="encore-generated-at" content="<!-- GENERATED_AT -->">
  <title><!-- TITLE --></title>
  <!-- HEAD_EXTRAS -->
  <script src="assets/js/data.js"></script>
</head>
<body data-page-id="<!-- PAGE_ID -->" data-visual-style="<!-- VISUAL_STYLE -->">
  <header>
    <a href="index.html"><!-- MINI_SEAL_SVG --></a>
    <nav class="encore-doc-nav"><!-- NAV_LINKS --></nav>
  </header>
  <main><!-- PAYLOAD --></main>
  <script src="assets/js/nav.js"></script>
  <!-- SCRIPTS -->
</body>
</html>
```

## Reglas

- **Quien genera la página completa todos los marcadores menos dos:** `<!-- MINI_SEAL_SVG -->` y `<!-- NAV_LINKS -->` se
  quedan como están. Los completa el Publisher al final.
- `lang` es el idioma de `doc_language`. El ejemplo está en español.
- El estilo (CSS) va en la misma página, según `.config.json.interview.visualStyle`.
- `assets/js/data.js` lo genera el Publisher y va antes de cualquier script que use `window.RV_DATA`.
- `assets/js/nav.js` marca con `aria-current="page"` el enlace del menú cuyo `data-page-id` es el de la página. Si no existe
  cuando el Publisher integra el sitio, lo escribe él.
- Las páginas de `features/` están una carpeta más abajo: sus rutas a `assets/` y a las demás páginas llevan `../` delante.
