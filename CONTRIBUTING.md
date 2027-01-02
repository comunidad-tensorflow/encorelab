# Contributing

**[English](#english)** · **[Español](#español)** · **[Português](#português)**

## English

Thank you for wanting to improve EncoreLab. The project's golden rule also applies to contributions: **the agent claims,
the kernel verifies**. Every change comes with a test that proves it.

You can write issues and pull requests in English, Spanish, or Portuguese.

### Set up your environment

```bash
git clone https://github.com/comunidad-tensorflow/encorelab && cd encorelab
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q && encorelab agents doctor
```

The kernel uses only the Python standard library (≥ 3.9). Do not add runtime dependencies.

### Workflow

1. Open an issue before a large change, so we can agree on the approach.
2. Create a branch from `main` (`feat/…`, `fix/…`, `docs/…`).
3. Small commits. The project's history is written in Spanish; yours can be in any of the three languages.
4. `pytest -q` and `encorelab agents doctor` pass.
5. Open a pull request with the template: say what changed and how you tested it.

### Agents (skills)

Each agent is a folder in `encorelab/locales/<language>/skills/<bucket>/<team>/<name>/`, with `SKILL.md` and
`agents/openai.yaml`. `encorelab agents doctor` checks the frontmatter and the invariants. The agents in `vendored/` keep
their license (see `THIRD_PARTY_NOTICES.md`).

### Languages

EncoreLab speaks Spanish, English, and Brazilian Portuguese, and a change to a text goes into all three. Spanish is the
source: it changes there first. A test fails if a message, an agent, or a guide exists in one language and not in another.

If you only speak one of them, write your change in that language and say so in the pull request: we will help with the
other two. How to translate is in [`i18n/TRADUCIR.md`](i18n/TRADUCIR.md), and the names and terms are in
[`i18n/GLOSARIO.md`](i18n/GLOSARIO.md) (both in Spanish). To check your work:

```bash
python tests/paridad_agentes.py en encore-scout     # one agent against the Spanish one
python tests/paridad_docs.py pt MANUAL              # one guide
```

Code and internal names are in English. Comments are in Spanish.

## Español

Gracias por querer mejorar EncoreLab. La regla de oro del proyecto también vale para las contribuciones: **el agente
declara, el kernel verifica**. Todo cambio llega con una prueba que lo demuestre.

Puedes escribir issues y pull requests en español, inglés o portugués.

### Preparar el entorno

```bash
git clone https://github.com/comunidad-tensorflow/encorelab && cd encorelab
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q && encorelab agents doctor
```

El kernel usa solo la biblioteca estándar de Python (≥ 3.9). No agregues dependencias de ejecución.

### Flujo

1. Abre un issue antes de un cambio grande, para acordar el enfoque.
2. Crea una rama desde `main` (`feat/…`, `fix/…`, `docs/…`).
3. Commits pequeños. La historia del proyecto está en español; los tuyos pueden ir en cualquiera de los tres idiomas.
4. `pytest -q` y `encorelab agents doctor` en verde.
5. Abre un pull request con la plantilla: di qué cambió y cómo lo probaste.

### Agentes (skills)

Cada agente es una carpeta en `encorelab/locales/<idioma>/skills/<bucket>/<equipo>/<nombre>/`, con `SKILL.md` y
`agents/openai.yaml`. `encorelab agents doctor` revisa que el encabezado y las invariantes estén bien. Los agentes de
`vendored/` conservan su licencia (ver `THIRD_PARTY_NOTICES.md`).

### Idiomas

EncoreLab habla español, inglés y portugués de Brasil, y un cambio de texto va en los tres. El español es el original:
cambia primero ahí. Una prueba falla si un mensaje, un agente o una guía existe en un idioma y no en otro.

Si hablas solo uno, escribe tu cambio en ese idioma y dilo en el pull request: te ayudamos con los otros dos. Cómo se
traduce está en [`i18n/TRADUCIR.md`](i18n/TRADUCIR.md), y los nombres y términos, en
[`i18n/GLOSARIO.md`](i18n/GLOSARIO.md). Para revisar tu trabajo:

```bash
python tests/paridad_agentes.py en encore-scout     # un agente contra el de español
python tests/paridad_docs.py pt MANUAL              # una guía
```

El código y los nombres internos van en inglés. Los comentarios, en español.

## Português

Obrigado por querer melhorar o EncoreLab. A regra de ouro do projeto também vale para as contribuições: **o agente
declara, o kernel verifica**. Toda mudança chega com um teste que a comprova.

Você pode escrever issues e pull requests em português, espanhol ou inglês.

### Preparar o ambiente

```bash
git clone https://github.com/comunidad-tensorflow/encorelab && cd encorelab
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest -q && encorelab agents doctor
```

O kernel usa só a biblioteca padrão do Python (≥ 3.9). Não adicione dependências de execução.

### Fluxo

1. Abra uma issue antes de uma mudança grande, para combinar a abordagem.
2. Crie uma branch a partir de `main` (`feat/…`, `fix/…`, `docs/…`).
3. Commits pequenos. O histórico do projeto está em espanhol; os seus podem ser em qualquer um dos três idiomas.
4. `pytest -q` e `encorelab agents doctor` passando.
5. Abra um pull request com o modelo: diga o que mudou e como você testou.

### Agentes (skills)

Cada agente é uma pasta em `encorelab/locales/<idioma>/skills/<bucket>/<equipe>/<nome>/`, com `SKILL.md` e
`agents/openai.yaml`. `encorelab agents doctor` confere se o cabeçalho e as invariantes estão certos. Os agentes de
`vendored/` mantêm a própria licença (veja `THIRD_PARTY_NOTICES.md`).

### Idiomas

O EncoreLab fala espanhol, inglês e português do Brasil, e uma mudança de texto vai nos três. O espanhol é o original: a
mudança começa por ele. Um teste falha se uma mensagem, um agente ou um guia existe em um idioma e não em outro.

Se você fala só um deles, escreva sua mudança nesse idioma e avise no pull request: ajudamos com os outros dois. Como
traduzir está em [`i18n/TRADUCIR.md`](i18n/TRADUCIR.md), e os nomes e termos, em [`i18n/GLOSARIO.md`](i18n/GLOSARIO.md)
(os dois em espanhol). Para conferir seu trabalho:

```bash
python tests/paridad_agentes.py en encore-scout     # um agente comparado com o de espanhol
python tests/paridad_docs.py pt MANUAL              # um guia
```

O código e os nomes internos ficam em inglês. Os comentários, em espanhol.
