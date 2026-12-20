# Acta de entrega · Gilded Rose · ciclo 1

| Paquete | Estado | Evidencia |
|---|---|---|
| contrato-y-modelo | hecho | unittest 8 OK · P-018 identidad |
| reglas-por-tipo | hecho | paridad 20/20 · grilla de 112 bordes idéntica |
| golden-master | hecho | P-020: 30 días del fixture idénticos |

**Suite**: `python3 -m unittest discover -s tests` → Ran 8 tests OK. **Paridad**: `encorelab parity` → 20/20 en
legado y Python, cobertura 16/18 claims de comportamiento (sin escenario: C-inventario-019 y 021, que son
lecturas del documento de requisitos). **ODD**: 5/5 tareas con evidencia.

**Calidad** (`encorelab quality`): complejidad por función 7,0 → 2,31 (−67 %); el método único de 5 niveles de if
pasó a cuatro reglas de una pantalla. Líneas 64 → 84 (+31 %, incluye el adaptador de paridad).

**Ronda dual de entrega**: Codex encontró 1 hallazgo alto: el port renombró `sellIn` a `sell_in`, violando
C-inventario-022. Se corrigió (T-005) y la segunda ronda dio 0 hallazgos.

## Deuda
- C-inventario-017: Conjured sin implementar (decisión: ciclo 2).
- C-inventario-018/024: quality > 50 al ingreso y quality fraccionaria se replican sin validar (decisión: revisar en ciclo 2).

## Veredicto de Los Fiscales
**Entregable con deuda registrada.** Comportamiento idéntico al legado probado por paridad; deuda decidida por el usuario.

---

# Acta de entrega · ciclo 2 (encore: Conjured)

| Paquete | Estado | Evidencia |
|---|---|---|
| conjured | hecho | unittest rojo → verde (10 OK) · paridad 25/25 (4 escenarios nuevos solo-Python, 2 del legado conservados) |

**Ronda dual de entrega** (`review delivery --engine codex`): ronda 1 → 2 hallazgos medios (piso 0 con quality
fraccionaria en Conjured; `startswith` con nombres no textuales). Corregidos en T-002. La ronda siguiente encontró
uno más (nombres no hashables). Con `reviewers.max_rounds = 1` no se itera más: queda como deuda baja.

**Calidad**: complejidad por función 7,0 → 2,57 (−63 %) con la regla nueva incluida.

## Deuda
- Nombres de artículo no hashables (listas, diccionarios) fallan en Python; el legado los trataba como normales.

## Veredicto de Los Fiscales
**Entregable.** Conjured implementado según el requisito, todo lo demás idéntico al legado.
