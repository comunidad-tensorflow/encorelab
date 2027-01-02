# Cómo contribuir

Gracias por querer mejorar EncoreLab. La regla de oro del proyecto también vale para las contribuciones:
**el agente declara, el kernel verifica**. Todo cambio llega con una prueba que lo demuestre.

## Preparar el entorno

```bash
git clone https://github.com/comunidad-tensorflow/encorelab && cd encorelab
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q && encorelab agents doctor
```

El kernel usa solo la biblioteca estándar de Python (≥ 3.9). No agregues dependencias de ejecución.

## Flujo

1. Abre un issue antes de un cambio grande, para acordar el enfoque.
2. Crea una rama desde `main` (`feat/…`, `fix/…`, `docs/…`).
3. Commits pequeños con mensajes en presente: `feat: piloto automático detiene en cachos bloqueantes`.
4. `pytest -q` y `encorelab agents doctor` en verde.
5. Abre un pull request con el template; describe qué cambió y cómo lo probaste.

## Agentes (skills)

Cada agente es una carpeta en `encorelab/locales/es/skills/<bucket>/<equipo>/<nombre>/` con `SKILL.md` y `agents/openai.yaml`.
`encorelab agents doctor` revisa que el frontmatter y las invariantes estén bien. Los agentes de `vendored/` se
copian con sus textos traducidos al español y conservan su licencia (ver `THIRD_PARTY_NOTICES.md`).

## Idioma

Documentación y mensajes en español (de Chile, sin modismos que confundan). Código y nombres internos en inglés.
