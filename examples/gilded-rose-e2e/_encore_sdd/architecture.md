# Arquitectura actual (as-is)

```mermaid
flowchart LR
  caller[(sistema que llama, desconocido C-proyecto-008)] --> Shop[Shop.updateQuality]
  Shop --> Item[Item x N en memoria]
```

Un módulo, una clase de servicio, sin persistencia ni integraciones (C-proyecto-001, 006, C-proyecto-009).
Punto de dolor: la variación por tipo de artículo está codificada en condicionales anidados (C-inventario-015).
