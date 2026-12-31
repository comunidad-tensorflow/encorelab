# Bases vectoriales (pgvector, Pinecone, Qdrant, Chroma, Weaviate, Milvus, FAISS)

## Qué mirar
- **Modelo de embeddings y su versión**, dimensiones y métrica (coseno, producto interno, euclídea). Cambiar el modelo
  obliga a re-generar todos los vectores: es la decisión más cara.
- Qué se vectoriza (documentos, fragmentos), cómo se corta (chunking: tamaño y solapamiento) y qué metadatos acompañan
  a cada vector (fuente, fecha, permisos, idioma).
- Tipo de índice (HNSW, IVF, plano) y sus parámetros; recall vs. latencia.
- Relación con la fuente: cómo se actualiza o borra un vector cuando cambia o se elimina el documento original.
- Permisos: si los metadatos permiten filtrar lo que cada usuario puede ver.

## Buenas prácticas para la versión nueva
- Guardar junto a cada vector: id del documento fuente, versión del modelo de embeddings, hash del contenido, fecha.
- Pipeline de re-indexación reproducible (desde la fuente, no desde los vectores).
- Filtros por metadatos para multi-tenant y permisos; nunca exponer contenido que el usuario no puede ver.
- Si ya hay PostgreSQL y el volumen es moderado (millones, no miles de millones), considerar pgvector antes que otro
  servicio: menos piezas, transacciones y respaldo comunes.
- Medir: conjunto de preguntas de prueba con respuestas esperadas (recall@k) antes y después de migrar.
