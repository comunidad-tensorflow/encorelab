# Flujo · un día por artículo

```mermaid
flowchart TD
  A[artículo] --> B{tipo por nombre exacto}
  B -->|normal| C[quality −1 si > 0]
  B -->|Aged Brie| D[quality +1 si < 50]
  B -->|Backstage| E[+1, +2 si sellIn<11, +3 si sellIn<6, tope 50]
  B -->|Sulfuras| S[sin cambios]
  C & D & E --> F[sellIn −1]
  F --> G{sellIn < 0?}
  G -->|normal| H[quality −1 si > 0]
  G -->|Aged Brie| I[quality +1 si < 50]
  G -->|Backstage| J[quality = 0]
```
