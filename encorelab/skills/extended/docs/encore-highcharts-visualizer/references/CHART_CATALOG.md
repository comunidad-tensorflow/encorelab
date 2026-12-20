# Catálogo de gráficos Highcharts

Referencia completa de los más de 40 tipos de gráfico con orientación de uso y ejemplos de opciones.

---

## 1. Line & Spline

**Cuándo usar:** Tendencias a lo largo del tiempo, series temporales, evolución de métricas.

**Variantes:** `line`, `spline` (curvas suaves), `step` (escalones)

```javascript
{
    chart: { type: 'line' },
    title: { text: 'Título del gráfico' },
    xAxis: { categories: ['Ene','Feb','Mar','Abr','May','Jun'] },
    yAxis: { title: { text: 'Valores' } },
    plotOptions: {
        line: {
            dataLabels: { enabled: true },
            enableMouseTracking: true
        }
    },
    series: [{
        name: 'Serie A',
        data: [7, 6.9, 9.5, 14.5, 18.2, 21.5]
    }]
}
```

---

## 2. Area & Areaspline

**Cuándo usar:** Tendencias con volumen/magnitud, composición a lo largo del tiempo (stacked).

**Variantes:** `area`, `areaspline`, `arearange`, `areasplinerange`

```javascript
{
    chart: { type: 'areaspline' },
    plotOptions: {
        areaspline: {
            fillOpacity: 0.3,
            marker: { enabled: false }
        }
    },
    series: [{ name: 'Serie', data: [...] }]
}
```

**Stacked area** para composición:
```javascript
plotOptions: {
    area: {
        stacking: 'normal', // o 'percent' para 100%
        lineWidth: 1,
        marker: { enabled: false }
    }
}
```

---

## 3. Column & Bar

**Cuándo usar:** Comparación entre categorías discretas. Column = vertical, Bar = horizontal.

**Variantes:** `column`, `bar`, `columnrange`, `columnpyramid`

```javascript
{
    chart: { type: 'column' },
    xAxis: { categories: ['A', 'B', 'C', 'D'] },
    plotOptions: {
        column: {
            borderRadius: 5,
            dataLabels: { enabled: true }
        }
    },
    series: [
        { name: 'Serie 1', data: [49, 71, 106, 129] },
        { name: 'Serie 2', data: [83, 78, 98, 93] }
    ]
}
```

**Stacked / Grouped / Percent:**
```javascript
plotOptions: {
    column: {
        stacking: 'normal', // 'percent' para 100%
        groupPadding: 0.1,
        pointPadding: 0.05
    }
}
```

---

## 4. Pie & Donut

**Cuándo usar:** Composición de un todo, proporciones, participación de mercado. Máximo 7-8 porciones.

```javascript
{
    chart: { type: 'pie' },
    plotOptions: {
        pie: {
            allowPointSelect: true,
            cursor: 'pointer',
            dataLabels: {
                enabled: true,
                format: '<b>{point.name}</b>: {point.percentage:.1f}%'
            },
            showInLegend: true
        }
    },
    series: [{
        name: 'Participación',
        colorByPoint: true,
        data: [
            { name: 'Ítem A', y: 45 },
            { name: 'Ítem B', y: 26.8 },
            { name: 'Ítem C', y: 12.8, sliced: true, selected: true },
            { name: 'Otros', y: 15.4 }
        ]
    }]
}
```

**Donut** (pie con innerSize):
```javascript
plotOptions: { pie: { innerSize: '60%' } }
```

**Semi-circle donut:**
```javascript
plotOptions: {
    pie: {
        innerSize: '50%',
        startAngle: -90,
        endAngle: 90,
        center: ['50%', '75%']
    }
}
```

---

## 5. Scatter & Bubble

**Cuándo usar:** Correlación entre dos variables (scatter), tres variables (bubble).

**Requiere:** `highcharts-more.js` para bubble.

```javascript
// Scatter
{ chart: { type: 'scatter' },
  xAxis: { title: { text: 'Variable X' } },
  yAxis: { title: { text: 'Variable Y' } },
  series: [{ data: [[1,2],[3,4],[5,1],[7,8]] }]
}

// Bubble
{ chart: { type: 'bubble' },
  series: [{ data: [[9,81,63],[98,5,89],[51,50,73]] }] // [x, y, z]
}
```

---

## 6. Heatmap

**Cuándo usar:** Matriz de valores, patrones en dos dimensiones, calendarios de actividad.

**Requiere:** `modules/heatmap.js`

```javascript
{
    chart: { type: 'heatmap' },
    colorAxis: {
        min: 0,
        minColor: '#FFFFFF',
        maxColor: '#c4463a'
    },
    series: [{
        borderWidth: 1,
        data: [[0,0,10],[0,1,19],[1,0,92],[1,1,58]], // [x, y, value]
        dataLabels: { enabled: true, color: '#000' }
    }]
}
```

---

## 7. Treemap & Sunburst

**Cuándo usar:** Jerarquías, proporción dentro de categorías, presupuestos.

**Requiere:** `modules/treemap.js`, `modules/sunburst.js`

```javascript
// Treemap
{
    chart: { type: 'treemap' },
    series: [{
        layoutAlgorithm: 'squarified',
        data: [
            { name: 'A', value: 6, colorValue: 1 },
            { name: 'B', value: 3, colorValue: 2 },
            { name: 'C', value: 4, colorValue: 3 }
        ]
    }]
}

// Sunburst (jerárquico con parent/id)
{
    chart: { type: 'sunburst' },
    series: [{
        data: [
            { id: '0', name: 'Raíz' },
            { id: '1', parent: '0', name: 'Hijo A', value: 5 },
            { id: '2', parent: '0', name: 'Hijo B', value: 3 }
        ]
    }]
}
```

---

## 8. Gauge & Solid Gauge

**Cuándo usar:** KPIs, progreso, indicadores de estado, velocímetros.

**Requiere:** `highcharts-more.js`, `modules/solid-gauge.js`

```javascript
// Solid Gauge (estilo moderno)
{
    chart: { type: 'solidgauge' },
    pane: {
        startAngle: -90, endAngle: 90,
        background: {
            backgroundColor: '#EEE',
            innerRadius: '60%', outerRadius: '100%',
            shape: 'arc'
        }
    },
    yAxis: { min: 0, max: 100, stops: [
        [0.1, '#55BF3B'], [0.5, '#DDDF0D'], [0.9, '#DF5353']
    ]},
    series: [{ name: 'Progreso', data: [73], innerRadius: '60%' }]
}
```

---

## 9. Sankey & Dependency Wheel

**Cuándo usar:** Flujos, transferencias, relaciones entre entidades.

**Requiere:** `modules/sankey.js`, `modules/dependency-wheel.js`

```javascript
// Sankey
{
    chart: { type: 'sankey' },
    series: [{
        keys: ['from', 'to', 'weight'],
        data: [
            ['Brasil', 'EE. UU.', 5], ['Brasil', 'Europa', 3],
            ['EE. UU.', 'Asia', 2], ['Europa', 'Asia', 1]
        ]
    }]
}
```

---

## 10. Funnel & Pyramid

**Cuándo usar:** Embudos de conversión, procesos secuenciales con pérdida.

**Requiere:** `modules/funnel.js`

```javascript
{
    chart: { type: 'funnel' },
    plotOptions: { funnel: { neckWidth: '30%', neckHeight: '25%' } },
    series: [{
        data: [
            ['Visitantes', 15654], ['Descargas', 4064],
            ['Registro', 1987], ['Compra', 976], ['Renovación', 846]
        ]
    }]
}
```

---

## 11. Wordcloud

**Cuándo usar:** Frecuencia de palabras, etiquetas, términos populares.

**Requiere:** `modules/wordcloud.js`

```javascript
{
    chart: { type: 'wordcloud' },
    series: [{
        data: [
            { name: 'JavaScript', weight: 15 },
            { name: 'Python', weight: 12 },
            { name: 'React', weight: 8 }
        ]
    }]
}
```

---

## 12. Network Graph

**Cuándo usar:** Relaciones entre entidades, grafos, redes sociales.

**Requiere:** `modules/networkgraph.js`

```javascript
{
    chart: { type: 'networkgraph' },
    plotOptions: {
        networkgraph: {
            layoutAlgorithm: { enableSimulation: true },
            keys: ['from', 'to']
        }
    },
    series: [{
        data: [['A','B'],['B','C'],['C','D'],['D','A'],['B','D']]
    }]
}
```

---

## 13. Box Plot & Histogram

**Cuándo usar:** Distribución estadística, cuartiles, outliers.

**Requiere:** `highcharts-more.js`, `modules/histogram-bellcurve.js`

```javascript
// Box Plot
{
    chart: { type: 'boxplot' },
    series: [{
        data: [
            [760, 801, 848, 895, 965], // [low, q1, median, q3, high]
            [733, 853, 939, 980, 1080]
        ]
    }]
}
```

---

## 14. Stock Charts (Highstock)

**Cuándo usar:** Datos financieros, series temporales con range selector, navigator.

**Requiere:** `stock/highstock.js` (reemplaza a highcharts.js)

```javascript
Highcharts.stockChart('container', {
    rangeSelector: { selected: 1 },
    series: [{
        name: 'AAPL',
        data: [[Date.UTC(2024,0,1), 150], [Date.UTC(2024,0,2), 152], ...],
        tooltip: { valueDecimals: 2 }
    }]
});
```

---

## 15. Maps (Highmaps)

**Cuándo usar:** Datos geográficos, mapas coropléticos.

**Requiere:** `maps/highmaps.js` (reemplaza a highcharts.js) + mapa GeoJSON

---

## 16. Gantt Chart

**Cuándo usar:** Planificación, cronogramas, gestión de proyectos.

**Requiere:** `gantt/highcharts-gantt.js` (reemplaza a highcharts.js)

---

## 17. Otros tipos

- **Lollipop**: `modules/lollipop.js` — barras con un punto al final
- **Dumbbell**: `modules/dumbbell.js` — antes/después, rango entre dos puntos
- **Timeline**: `modules/timeline.js` — eventos a lo largo del tiempo
- **Venn**: `modules/venn.js` — diagramas de Venn
- **Waterfall**: tipo `waterfall` — descomposición de valores
- **Polar / Spider**: usando `chart: { polar: true }` — comparación multidimensional
- **3D Charts**: usando `highcharts-3d.js` — versiones 3D de column, pie, scatter

---

## Combinando gráficos (Dual Axis / Mixed)

```javascript
{
    yAxis: [
        { title: { text: 'Ingresos (R$)' } },
        { title: { text: 'Unidades' }, opposite: true }
    ],
    series: [
        { type: 'column', name: 'Unidades', data: [...], yAxis: 1 },
        { type: 'spline', name: 'Ingresos', data: [...], yAxis: 0 }
    ]
}
```

## Drilldown

**Requiere:** `modules/drilldown.js`

```javascript
{
    series: [{
        name: 'Categorías',
        data: [
            { name: 'Frutas', y: 55, drilldown: 'frutas' },
            { name: 'Verduras', y: 25, drilldown: 'vegetais' }
        ]
    }],
    drilldown: {
        series: [
            { id: 'frutas', data: [['Manzana',30],['Banana',15],['Naranja',10]] },
            { id: 'vegetais', data: [['Zanahoria',10],['Tomate',8],['Lechuga',7]] }
        ]
    }
}
```
