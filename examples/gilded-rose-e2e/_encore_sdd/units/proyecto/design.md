# proyecto — Diseño

_Prosa del Writer arriba de este bloque; afirmaciones verificadas abajo._

<!-- encorelab:claims:begin -->
> Bloque generado por `encorelab render` a partir de `claims/`. No editar a mano: edite las claims.

### Entidades y datos
| ID | Afirmación | Confianza | Evidencia |
|----|------------|-----------|-----------|
| C-proyecto-006 | No hay persistencia ni base de datos: el estado son objetos Item en memoria que updateQuality muta en el lugar y devuelve. | 🟡 INFERIDO | `src/gilded_rose.js:1-7`, `src/gilded_rose.js:60` |

### Contratos e integraciones
| ID | Afirmación | Confianza | Evidencia |
|----|------------|-----------|-----------|
| C-proyecto-003 | El fixture de texttest imprime, por cada día, nombre, sellIn y quality de 9 artículos de ejemplo; es el candidato natural a prueba de aprobación (golden master) para la paridad. | 🟡 INFERIDO | `test/texttest_fixture.js:3-28` |
| C-proyecto-007 | Única dependencia es jest (desarrollo); no hay integraciones externas. | 🟡 INFERIDO | `package.json:24-26` |

### Decisiones y deuda
| ID | Afirmación | Confianza | Evidencia |
|----|------------|-----------|-----------|
| C-proyecto-009 | Arquitectura actual: una sola clase de servicio (Shop) que opera sobre objetos de datos (Item) en memoria; no hay capas, interfaces ni puntos de extensión por tipo de artículo. | 🟡 INFERIDO | `src/gilded_rose.js:1-12`, `src/gilded_rose.js:63-66` |
| C-proyecto-001 | Es una biblioteca JavaScript de un solo módulo (src/gilded_rose.js) que exporta las clases Item y Shop; no hay servidor, CLI propia ni interfaz de usuario. | 🟡 INFERIDO | `src/gilded_rose.js:1-67` |
| C-proyecto-004 | El fixture marca 'Conjured Mana Cake' como artículo que aún no funciona correctamente. | 🟢 CONFIRMADO | `test/texttest_fixture.js:14-15` |
| C-proyecto-005 | Toda la lógica de negocio vive en un único método updateQuality con condicionales anidados hasta 5 niveles y nombres de artículo literales repetidos. | 🟡 INFERIDO | `src/gilded_rose.js:13-62` |

_Resumen de la unidad `proyecto`: 🟢 1 · 🟡 7 · 🔴 1_
<!-- encorelab:claims:end -->
