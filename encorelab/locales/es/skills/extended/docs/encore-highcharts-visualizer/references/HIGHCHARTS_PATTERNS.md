# Patrones de Highcharts.js

Referencia de patrones de código probados para generar gráficos Highcharts profesionales.

---

## Plantilla HTML completa

```html
<!DOCTYPE html>
<html lang="es">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>[Título del gráfico]</title>
    
    <!-- Highcharts Core (obligatorio) -->
    <script src="https://code.highcharts.com/highcharts.js"></script>
    <!-- Módulos extra según la necesidad (ver tabla en SKILL.md) -->
    <script src="https://code.highcharts.com/modules/exporting.js"></script>
    <script src="https://code.highcharts.com/modules/export-data.js"></script>
    <script src="https://code.highcharts.com/modules/accessibility.js"></script>
    
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            background: #f5f7fa;
            padding: 20px;
        }
        #container {
            max-width: 900px;
            margin: 0 auto;
            background: #fff;
            border-radius: 12px;
            box-shadow: 0 2px 20px rgba(0,0,0,0.08);
            padding: 10px;
        }
        /* Para múltiples gráficos (dashboard) */
        .chart-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(400px, 1fr));
            gap: 20px;
            max-width: 1200px;
            margin: 0 auto;
        }
        .chart-card {
            background: #fff;
            border-radius: 12px;
            box-shadow: 0 2px 20px rgba(0,0,0,0.08);
            padding: 10px;
        }
    </style>
</head>
<body>
    <div id="container"></div>
    <script>
        Highcharts.chart('container', {
            // Opciones del gráfico aquí
        });
    </script>
</body>
</html>
```

## Opciones globales recomendadas

Aplicar antes de crear cualquier gráfico:

```javascript
Highcharts.setOptions({
    lang: {
        months: ['Enero','Febrero','Marzo','Abril','Mayo','Junio',
                 'Julio','Agosto','Septiembre','Octubre','Noviembre','Diciembre'],
        shortMonths: ['Ene','Feb','Mar','Abr','May','Jun',
                      'Jul','Ago','Sep','Oct','Nov','Dic'],
        weekdays: ['Domingo','Lunes','Martes','Miércoles','Jueves','Viernes','Sábado'],
        decimalPoint: ',',
        thousandsSep: '.',
        loading: 'Cargando...',
        noData: 'Sin datos para mostrar',
        downloadPNG: 'Descargar como PNG',
        downloadJPEG: 'Descargar como JPEG',
        downloadPDF: 'Descargar como PDF',
        downloadSVG: 'Descargar como SVG',
        downloadCSV: 'Descargar como CSV',
        downloadXLS: 'Descargar como XLS',
        viewData: 'Ver tabla de datos',
        printChart: 'Imprimir gráfico',
        viewFullscreen: 'Pantalla completa',
        exitFullscreen: 'Salir de pantalla completa',
        contextButtonTitle: 'Menú del gráfico'
    }
});
```

## Paletas de colores profesionales

```javascript
// Paleta predeterminada de Highcharts (buena para la mayoría de los casos)
// Es la predeterminada, no hace falta definirla

// Paleta Corporate Blue (azul corporativo)
colors: ['#2f7ed8','#0d233a','#8bbc21','#910000','#1aadce',
         '#492970','#f28f43','#77a1e5','#c42525','#a6c96a']

// Paleta vibrante moderna
colors: ['#6366f1','#8b5cf6','#ec4899','#f43f5e','#f97316',
         '#eab308','#22c55e','#06b6d4','#3b82f6','#a855f7']

// Paleta Dark Mode
colors: ['#7cb5ec','#90ed7d','#f7a35c','#8085e9','#f15c80',
         '#e4d354','#2b908f','#f45b5b','#91e8e1','#b2e87e']

// Paleta Earth Tones (tonos tierra)
colors: ['#8c564b','#e377c2','#7f7f7f','#bcbd22','#17becf',
         '#d62728','#1f77b4','#ff7f0e','#2ca02c','#9467bd']
```

## Tema Dark Mode completo

```javascript
const darkTheme = {
    chart: {
        backgroundColor: '#1a1a2e',
        style: { fontFamily: "'Segoe UI', Roboto, sans-serif" }
    },
    title: { style: { color: '#e0e0e0' } },
    subtitle: { style: { color: '#a0a0a0' } },
    xAxis: {
        gridLineColor: '#2a2a4a',
        labels: { style: { color: '#b0b0b0' } },
        lineColor: '#3a3a5a',
        tickColor: '#3a3a5a',
        title: { style: { color: '#c0c0c0' } }
    },
    yAxis: {
        gridLineColor: '#2a2a4a',
        labels: { style: { color: '#b0b0b0' } },
        title: { style: { color: '#c0c0c0' } }
    },
    legend: {
        itemStyle: { color: '#c0c0c0' },
        itemHoverStyle: { color: '#fff' }
    },
    tooltip: {
        backgroundColor: 'rgba(20,20,40,0.95)',
        borderColor: '#4a4a6a',
        style: { color: '#e0e0e0' }
    },
    plotOptions: {
        series: {
            dataLabels: { color: '#c0c0c0' }
        }
    },
    credits: { style: { color: '#555' } }
};

// Aplicar el tema globalmente
Highcharts.setOptions(darkTheme);
```

## Tooltip formateado (patrones útiles)

```javascript
// Tooltip con moneda (R$)
tooltip: {
    pointFormat: '{series.name}: <b>R$ {point.y:,.2f}</b><br/>',
    shared: true,
    useHTML: true
}

// Tooltip con porcentaje
tooltip: {
    pointFormat: '{series.name}: <b>{point.y:.1f}%</b><br/>'
}

// Tooltip personalizado con HTML
tooltip: {
    useHTML: true,
    formatter: function() {
        return `<div style="padding:8px">
            <b style="font-size:14px">${this.key}</b><br/>
            <span style="color:${this.color}">●</span>
            ${this.series.name}: <b>${Highcharts.numberFormat(this.y, 0, ',', '.')}</b>
        </div>`;
    }
}

// Tooltip compartido (múltiples series)
tooltip: {
    shared: true,
    crosshairs: true,
    borderRadius: 8,
    shadow: true
}
```

## Formato de ejes

```javascript
// Eje Y con moneda
yAxis: {
    title: { text: 'Ingresos' },
    labels: {
        formatter: function() {
            return 'R$ ' + Highcharts.numberFormat(this.value, 0, ',', '.');
        }
    }
}

// Eje X temporal
xAxis: {
    type: 'datetime',
    dateTimeLabelFormats: {
        month: '%b %Y',
        year: '%Y'
    }
}

// Eje con categorías rotadas
xAxis: {
    categories: [...],
    labels: { rotation: -45, style: { fontSize: '11px' } }
}
```

## Animaciones

```javascript
// Animación de entrada
plotOptions: {
    series: {
        animation: {
            duration: 1500,
            easing: 'easeOutBounce'
        }
    }
}

// Animación escalonada (cada serie con retraso)
plotOptions: {
    series: {
        animation: { duration: 1000 },
        // cada punto aparece con retraso
        dataSorting: { enabled: true }
    }
}
```

## Responsividad

```javascript
responsive: {
    rules: [{
        condition: { maxWidth: 500 },
        chartOptions: {
            legend: { layout: 'horizontal', align: 'center', verticalAlign: 'bottom' },
            yAxis: { title: { text: null } },
            subtitle: { text: null }
        }
    }]
}
```

## Dashboard con múltiples gráficos

```html
<div class="chart-grid">
    <div class="chart-card" id="chart1"></div>
    <div class="chart-card" id="chart2"></div>
    <div class="chart-card" id="chart3"></div>
    <div class="chart-card" id="chart4"></div>
</div>
<script>
    // Tarjetas KPI + gráficos en grid
    Highcharts.chart('chart1', { /* opciones */ });
    Highcharts.chart('chart2', { /* opciones */ });
    Highcharts.chart('chart3', { /* opciones */ });
    Highcharts.chart('chart4', { /* opciones */ });
</script>
```

## Datos grandes (módulo Boost)

```javascript
// Para series con >10.000 puntos
// Incluir: <script src="https://code.highcharts.com/modules/boost.js"></script>
{
    boost: { useGPUTranslations: true },
    series: [{
        boostThreshold: 5000, // activar boost por encima de 5k puntos
        data: massiveDataArray
    }]
}
```

## Eventos útiles

```javascript
chart: {
    events: {
        load: function() {
            // Ejecutar después de que el gráfico se renderice
            console.log('Gráfico cargado');
        },
        redraw: function() {
            // Tras un resize o update
        }
    }
},
plotOptions: {
    series: {
        events: {
            click: function(e) {
                alert(e.point.category + ': ' + e.point.y);
            }
        },
        point: {
            events: {
                mouseOver: function() {
                    // Highlight on hover
                }
            }
        }
    }
}
```

## Anotaciones

```javascript
// Requiere: modules/annotations.js
annotations: [{
    labels: [{
        point: { x: 3, y: 150, xAxis: 0, yAxis: 0 },
        text: '¡Punto importante!',
        backgroundColor: 'rgba(255,255,255,0.9)',
        borderColor: '#666',
        shape: 'callout'
    }],
    labelOptions: {
        borderRadius: 5,
        padding: 10
    }
}]
```
