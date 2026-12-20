# Bases de grafos (Neo4j, Neptune, ArangoDB, JanusGraph)

## Qué mirar
- Etiquetas de nodos, tipos de relaciones y sus propiedades; restricciones de unicidad e índices.
- Consultas típicas (Cypher, Gremlin) y su profundidad; supernodos (nodos con millones de relaciones).
- Si el grafo es la fuente de verdad o una proyección de otra base.

## Buenas prácticas
- Modelo dirigido por las preguntas que se responden; relaciones con verbo claro.
- Restricciones de unicidad en las claves de negocio; índices en las propiedades de búsqueda.
- Evitar supernodos con nodos intermedios o particionado por tiempo.
- Si casi no hay recorridos de más de dos saltos, evaluar si un modelo relacional basta.
