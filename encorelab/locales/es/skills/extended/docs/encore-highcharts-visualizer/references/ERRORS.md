# Manejo de errores — Highcharts Visualizer

## Datos insuficientes o vacíos

**Síntoma:** El gráfico se renderiza vacío o con el mensaje "No data to display".

**Acción:** Configurar el módulo `noData` o verificar los datos antes de crear el gráfico:
```javascript
// Incluir: modules/no-data-to-display.js
lang: { noData: 'No hay datos disponibles para mostrar' },
noData: { style: { fontWeight: 'bold', fontSize: '16px', color: '#666' } }
```

Avisar al usuario:
> "Los datos proporcionados parecen estar vacíos o no se procesaron correctamente. ¿Podrías verificarlos?"

## Formato de datos incompatible

**Síntoma:** Error en la consola o gráfico con valores NaN/undefined.

**Acción:** Validar los datos con `scripts/parse_data.py` antes de embeberlos. El script convierte automáticamente
cadenas numéricas ("1.234,56" → 1234.56) y fechas en múltiples formatos.

## Módulo CDN no carga

**Síntoma:** Error "Highcharts is not defined" o tipo de gráfico no reconocido.

**Acción:** Verificar el orden de los scripts. El core `highcharts.js` debe ir primero, después los módulos.
Para Stock/Maps/Gantt, usar el respectivo script principal (highstock.js, highmaps.js, highcharts-gantt.js)
**en lugar de** highcharts.js, no junto con él.

Orden correcto:
```html
<script src="https://code.highcharts.com/highcharts.js"></script>
<script src="https://code.highcharts.com/highcharts-more.js"></script>
<script src="https://code.highcharts.com/modules/solid-gauge.js"></script>
<script src="https://code.highcharts.com/modules/exporting.js"></script>
<script src="https://code.highcharts.com/modules/accessibility.js"></script>
```

## Gráfico no responsivo

**Síntoma:** El gráfico no se redimensiona con la ventana, o queda cortado.

**Acción:** No definir un `chart.width` fijo. Usar un contenedor con CSS responsivo.
Asegurar que `chart.reflow` no esté deshabilitado.

```javascript
chart: { 
    // NO definir width/height fijos
    // Dejar que Highcharts se adapte al contenedor
    reflow: true
}
```

## Rendimiento lento con muchos datos

**Síntoma:** El gráfico se congela o tarda en renderizarse con >10.000 puntos.

**Acción:**
1. Incluir `modules/boost.js`
2. Configurar `boostThreshold: 5000` en la serie
3. Deshabilitar las animaciones: `plotOptions: { series: { animation: false } }`
4. Deshabilitar los markers: `marker: { enabled: false }`
5. Considerar agregar los datos (downsampling) mediante `scripts/analyze_data.py`

## Tooltips con valores incorrectos

**Síntoma:** El tooltip muestra "undefined" o un formato errado.

**Acción:** Verificar que los datos estén en el formato correcto para el tipo de gráfico.
Usar un `tooltip.formatter` personalizado para tener control total sobre el formato.

## Colores ilegibles

**Síntoma:** Series o etiquetas con contraste insuficiente.

**Acción:** Usar `Highcharts.getOptions().colors` para verificar la paleta activa.
Para dark mode, asegurar que las etiquetas/grid/ticks tengan colores claros.
El módulo accessibility avisa sobre problemas de contraste.

## CSV con otra codificación (UTF-8 BOM, Latin1)

**Síntoma:** Los caracteres especiales (tildes) aparecen como "�" o "Ã©".

**Acción:** `scripts/parse_data.py` intenta detectar la codificación automáticamente.
Si falla, forzar la codificación:
```bash
python scripts/parse_data.py datos.csv --encoding latin1
```

## Archivo Excel con múltiples hojas

**Síntoma:** Los datos extraídos son de la hoja equivocada.

**Acción:**
```bash
python scripts/parse_data.py datos.xlsx --sheet "Hoja2"
```
