"""1.8, antes de los tres idiomas: fallas de la instalación que ya existían.

- Un catálogo de agentes que no existe, está vacío o no trae las tres puertas de entrada es un error: ``install``,
  ``update`` e ``init`` se detienen antes de tocar el proyecto. Antes, ``update`` entendía que todos los agentes
  habían sido retirados y los borraba.
- ``init --chat-language`` y ``--doc-language`` se guardan en el estado. Antes se ignoraban sin aviso.
- La máquina de estados cuenta los actos como el README: cuatro actos y un encore.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from encorelab import ENCORE_DIR, export, global_setup, setup_wizard as sw
from encorelab.agents import installer, registry
from encorelab.agents.installer import MANIFEST, install, update
from encorelab.agents.registry import Registry
from encorelab.cli import AGENTS_ROOT
from encorelab.state import machine
from encorelab.state.machine import StateMachine
from tests.conftest import run_cli

REPO = Path(__file__).resolve().parent.parent
SKILLS = (".claude/skills", ".agents/skills")
DOORS = ("encorelab", "encoreauto", "encoreidea")
LANGS = ("chat_language", "doc_language")


# ------------------------------------------------------------------ ayudantes
def tree(root):
    """Cada archivo de la carpeta con su contenido: sirve para comprobar que un comando rechazado no tocó nada."""
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


def agents_of(root):
    return {d: sorted(p.name for p in (root / d).iterdir()) for d in SKILLS}


def catalogue(folder, names):
    """Un catálogo de prueba con solo esos agentes, sin copiar las 96 carpetas."""
    for name in names:
        skill = folder / "core" / "prueba" / name / "SKILL.md"
        skill.parent.mkdir(parents=True, exist_ok=True)
        skill.write_text(f"---\nname: {name}\ndescription: agente de prueba\n---\n\n# {name}\n", encoding="utf-8")
    return folder


def sub(tmp_path, name, *files):
    root = tmp_path / name
    root.mkdir()
    for rel in files:
        (root / rel).write_text("print('hola')\n", encoding="utf-8")
    return root


def prepared(tmp_path, name="proyecto", *args):
    """Un proyecto preparado con `init`, con los agentes del paquete instalados para Claude Code."""
    root = sub(tmp_path, name)
    assert run_cli(root, "init", "--yes", "--primary", "claude", "--secondary", "none", *args) == 0
    return root


def state(root):
    return json.loads((root / ENCORE_DIR / "state.json").read_text(encoding="utf-8"))


def langs(root):
    return tuple(state(root)[k] for k in LANGS)


def refused(capsys, rc, folder, why):
    """El rechazo: código 1, una línea que nombra la carpeta y dice por qué, sin rayas y sin volcado de Python."""
    out, err = capsys.readouterr()
    assert rc == 1 and out == ""
    assert err.startswith(f"✗ {why}") and str(folder) in err and "No cambié nada." in err
    assert "\u2014" not in err and "\u2013" not in err and "Traceback" not in err
    assert len(err.strip().splitlines()) == 1


@pytest.fixture(params=["no-existe", "vacia", "sin-puerta"])
def broken(request, tmp_path):
    """Una carpeta de agentes que no sirve: `(carpeta, cómo empieza el mensaje)`."""
    folder = tmp_path / "catalogos" / request.param
    if request.param == "no-existe":
        return folder, "No encuentro la carpeta de agentes: "
    folder.mkdir(parents=True)
    if request.param == "vacia":
        return folder, "La carpeta de agentes no trae ningún agente: "
    catalogue(folder, ["encorelab", "encoreauto", "encore-scout"])
    return folder, "A la carpeta de agentes le faltan comandos de entrada (encoreidea): "


class _Tty:
    def __init__(self, base):
        self._b = base

    def isatty(self):
        return True

    def __getattr__(self, name):
        return getattr(self._b, name)


@pytest.fixture
def person(monkeypatch):
    """Una persona en su terminal que acepta con Enter todo lo que el asistente de `init` propone.

    Devuelve la lista de preguntas que se le hicieron."""
    asked = []

    def typed(prompt=""):
        asked.append(prompt)
        assert len(asked) < 60, f"pregunta sin fin: {prompt}"
        return ""
    for name in machine.ASSISTANT_ENV:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr("builtins.input", typed)
    monkeypatch.setattr(sys, "stdin", _Tty(sys.stdin))
    return asked


# ------------------------------------------------------------------ falla 1: catálogo vacío o sin las puertas
def test_update_with_a_broken_catalogue_retires_nothing(tmp_path, broken, capsys):
    """Era la falla: `update --agents-root /no/existe` dejaba el proyecto sin agentes y terminaba con código 0."""
    folder, why = broken
    root = prepared(tmp_path)
    before, had = tree(root), agents_of(root)
    assert len(had[".claude/skills"]) >= 20 and set(DOORS) <= set(had[".claude/skills"])
    capsys.readouterr()
    refused(capsys, run_cli(root, "update", "--agents-root", str(folder)), folder, why)
    refused(capsys, run_cli(root, "update", "--json", "--agents-root", str(folder)), folder, why)
    with pytest.raises(registry.CatalogueError) as info:
        update(root, folder)
    assert str(info.value).startswith(why)
    assert agents_of(root) == had and tree(root) == before


def test_install_with_a_broken_catalogue_stops_before_touching_anything(tmp_path, broken, capsys):
    folder, why = broken
    new = sub(tmp_path, "nuevo")
    refused(capsys, run_cli(new, "agents", "install", "--agents-root", str(folder)), folder, why)
    assert list(new.iterdir()) == []                                # ni `.encorelab/` ni el archivo de entrada
    root = prepared(tmp_path)
    before = tree(root)
    capsys.readouterr()
    refused(capsys, run_cli(root, "agents", "install", "--engine", "codex", "--agents-root", str(folder)), folder, why)
    # la ruta a la medida suma equipos con `install` y espera un OSError: lo recibe, con el mismo mensaje
    with pytest.raises(OSError) as info:
        install(root, folder, ["claude-code"], only=["prueba"])
    assert isinstance(info.value, registry.CatalogueError) and str(info.value).startswith(why)
    assert tree(root) == before


def test_init_with_a_broken_catalogue_writes_nothing_and_asks_nothing(tmp_path, broken, capsys, monkeypatch, person):
    """`init` usa el catálogo del paquete. Si al paquete le falta, se dice antes de la primera pregunta."""
    folder, why = broken
    root = prepared(tmp_path)
    before = tree(root)
    capsys.readouterr()
    monkeypatch.setattr(sw, "AGENTS_ROOT", folder, raising=False)
    new = sub(tmp_path, "nuevo", "app.py")
    for args in (("init", "--yes"), ("init",)):                     # sin preguntas y con ellas
        refused(capsys, run_cli(new, *args), folder, why)
        assert sorted(p.name for p in new.iterdir()) == ["app.py"] and person == []
    # `init --force` pasa por `update`: tampoco retira ni reinstala nada
    refused(capsys, run_cli(root, "init", "--force", "--yes"), folder, why)
    assert tree(root) == before
    # sin agentes, lo que sigue sirviendo es `--bare`: no copia ni retira nada
    assert run_cli(new, "init", "--bare") == 0 and (new / ENCORE_DIR / "state.json").is_file()


def test_setup_with_a_broken_catalogue_writes_nothing_in_the_user_folder(tmp_path, broken, _user_home, capsys):
    """`encorelab setup` ya se detenía sin las puertas (`global_setup._sources`). Queda fijado que no escribe nada."""
    folder, _ = broken
    assert run_cli(tmp_path, "setup", "--agents-root", str(folder)) != 0
    err = capsys.readouterr().err
    assert err.startswith("✗ ") and "Traceback" not in err and list(_user_home.iterdir()) == []


def test_retire_does_nothing_when_the_catalogue_brings_no_agents(tmp_path):
    """La última defensa: de un catálogo sin agentes no se deduce que alguno fue retirado."""
    root = prepared(tmp_path)
    files = json.loads((root / MANIFEST).read_text(encoding="utf-8"))["files"]
    before, noted = tree(root), dict(files)
    assert installer._retire(root, files, set()) == ([], [])
    assert tree(root) == before and files == noted


def test_a_small_catalogue_with_the_doors_still_installs_and_retires(tmp_path):
    """La regla no frena lo que sí es una puesta al día: un catálogo con sus puertas retira lo que ya no trae."""
    small = catalogue(tmp_path / "chico", [*DOORS, "encore-scout"])
    new = sub(tmp_path, "nuevo")
    assert install(new, small, ["claude-code"])["agents"] == 4
    assert agents_of(new)[".claude/skills"] == sorted([*DOORS, "encore-scout"])
    root = prepared(tmp_path)
    res = update(root, small)
    assert ".claude/skills/encore-archaeologist" in res["retired"]
    assert agents_of(root)[".claude/skills"] == sorted([*DOORS, "encore-scout"])


def test_the_rule_is_for_installing_not_for_every_reader_of_the_catalogue(tmp_path, capsys):
    """El registro sigue leyendo catálogos vacíos o parciales (`agents list`, la ruta a la medida, las pruebas)."""
    assert Registry(AGENTS_ROOT).problem() is None and installer.catalogue_problem(tmp_path, AGENTS_ROOT) is None
    assert Registry(catalogue(tmp_path / "con-puertas", [*DOORS, "encore-scout"])).problem() is None
    assert registry.DOORS == global_setup.DOORS == DOORS             # las mismas puertas que copia `encorelab setup`
    assert issubclass(registry.CatalogueError, FileNotFoundError)    # el CLI lo muestra en una línea, con código 1
    empty = tmp_path / "vacia"
    empty.mkdir()
    for folder in (empty, tmp_path / "no-existe", catalogue(tmp_path / "chico", ["encore-scout"])):
        reg = Registry(folder)                                       # no lanza
        assert reg.problem() and str(folder) in reg.problem()
        assert run_cli(tmp_path, "agents", "list", "--agents-root", str(folder)) == 0
        assert ("1 agente\n" if len(reg.agents) == 1 else f"{len(reg.agents)} agentes") in capsys.readouterr().out
    # las puertas tienen que venir en un equipo que se instala: en `deprecated/` no cuentan
    old = tmp_path / "antiguo"
    catalogue(old, ["encorelab", "encoreauto"])
    (old / "deprecated" / "encoreidea").mkdir(parents=True)
    (old / "deprecated" / "encoreidea" / "SKILL.md").write_text("---\nname: encoreidea\ndescription: x\n---\n", encoding="utf-8")
    assert "encoreidea" in Registry(old).agents and "(encoreidea)" in Registry(old).problem()


def test_the_claude_ai_package_prepares_a_project_but_never_retires_agents(tmp_path):
    """El paquete para claude.ai no trae catálogo: sus agentes van como referencias. Su `init` sigue preparando el
    proyecto sin agentes, pero no toca los de un proyecto que ya los tiene (uno preparado en otro computador)."""
    export.export_claude_ai(tmp_path / "dist")
    skill = tmp_path / "dist" / "claude-ai" / "encorelab"
    assert not list((skill / "scripts" / "encorelab").rglob("skills")) and (skill / "references" / "agents").is_dir()

    def kernel(root, *args):
        return subprocess.run([sys.executable, "-I", str(skill / "scripts" / "run.py"), "--root", str(root), *args],
                              stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace")
    new = sub(tmp_path, "subido", "app.py")
    res = kernel(new, "init", "--project", "demo")                   # el paso 3 de su SKILL.md
    assert res.returncode == 0, res.stderr
    assert state(new)["project"] == "demo" and json.loads((new / MANIFEST).read_text(encoding="utf-8"))["agents"] == []
    assert kernel(new, "update").returncode == 0                     # sin agentes anotados no hay nada que retirar
    root = prepared(tmp_path)
    before = tree(root)
    said = "✗ Este proyecto tiene agentes instalados y el paquete de EncoreLab para claude.ai no los trae. No cambié nada."
    res = kernel(root, "update")
    assert res.returncode == 1 and res.stderr.startswith(said) and "vuelve a instalar" not in res.stderr
    res = kernel(root, "init", "--force", "--yes")
    assert res.returncode == 1 and res.stderr.startswith(said)
    assert tree(root) == before


# ------------------------------------------------------------------ falla 2: los idiomas de `init`
def test_init_saves_the_languages_asked_for(tmp_path):
    """Era la falla: `init --yes --chat-language pt --doc-language pt` dejaba «es» y «es»."""
    root = prepared(tmp_path, "pt", "--chat-language", "pt", "--doc-language", "pt")
    assert langs(root) == ("pt", "pt")
    assert langs(prepared(tmp_path, "uno", "--doc-language", " en ")) == ("es", "en")      # cada uno por separado
    assert langs(prepared(tmp_path, "nada")) == ("es", "es")                               # sin pedirlo: español
    assert langs(prepared(tmp_path, "hueco", "--chat-language", " ")) == ("es", "es")      # un valor vacío no es pedirlo
    bare = sub(tmp_path, "solo")
    assert run_cli(bare, "init", "--bare", "--chat-language", "pt") == 0 and langs(bare) == ("pt", "es")


def test_the_interview_saves_the_languages_asked_for(tmp_path, person):
    """El camino con preguntas: no pregunta el idioma, así que vale lo que se pidió en el argumento."""
    root = sub(tmp_path, "proyecto", "app.py")
    assert run_cli(root, "init", "--chat-language", "en", "--doc-language", "pt") == 0
    assert person and langs(root) == ("en", "pt")
    assert run_cli(root, "init", "--force") == 0 and langs(root) == ("en", "pt")           # y repetirlo no los pisa


def test_force_keeps_the_languages_of_the_project_unless_asked(tmp_path):
    root = prepared(tmp_path, "proyecto", "--chat-language", "pt", "--doc-language", "pt")
    sm = StateMachine(root)
    sm.state.update(phase="excavacion", completed=["init", "preflight", "reconocimiento"], route="rebuild")
    sm.save()
    assert run_cli(root, "init", "--force", "--yes") == 0 and langs(root) == ("pt", "pt")
    assert run_cli(root, "state", "set", "chat_language=fr") == 0                           # cambiado a mano después
    events = len(state(root)["events"])
    assert run_cli(root, "init", "--force", "--yes") == 0
    assert langs(root) == ("fr", "pt") and len(state(root)["events"]) == events            # sin pedirlo, nada cambia
    assert run_cli(root, "init", "--force", "--yes", "--doc-language", "en") == 0          # pedido: ese sí, y solo ese
    st = state(root)
    assert langs(root) == ("fr", "en") and st["phase"] == "excavacion" and st["route"] == "rebuild"
    assert st["events"][-1]["type"] == "set" and st["events"][-1]["fields"] == ["doc_language"]
    assert run_cli(root, "init", "--force", "--yes", "--doc-language", "en") == 0          # ya es ese: no se anota de nuevo
    assert len(state(root)["events"]) == len(st["events"])
    # lo mismo con `--bare --force`, que conserva el estado
    assert run_cli(root, "init", "--bare", "--force") == 0 and langs(root) == ("fr", "en")
    assert run_cli(root, "init", "--bare", "--force", "--chat-language", "pt") == 0
    assert langs(root) == ("pt", "en") and state(root)["phase"] == "excavacion"


def test_a_damaged_state_starts_again_with_the_languages_asked_for(tmp_path, capsys):
    root = prepared(tmp_path, "proyecto", "--chat-language", "pt")
    (root / ENCORE_DIR / "state.json").write_text("{esto no es json", encoding="utf-8")
    assert run_cli(root, "init", "--force", "--yes", "--chat-language", "en") == 0
    assert langs(root) == ("en", "es") and list((root / ENCORE_DIR).glob("state.json.respaldo-*"))


# ------------------------------------------------------------------ falla 3: cuatro actos y un encore
def test_the_state_machine_counts_the_acts_like_the_readme():
    """El README es la referencia: «Cuatro actos y un encore», con el Acto 0 antes y cada acto con su comando."""
    section = (REPO / "README.es.md").read_text(encoding="utf-8").split("Cuatro actos y un encore", 1)[1].split("\n## ", 1)[0]
    in_readme = dict(re.findall(r'"Acto (0|[IV]+) · (/encore\w+)', section))
    in_doc = dict(re.findall(r"^\s*Acto (0|[IV]+)\s*·[^(\n]*\((/encore\w+)\)", machine.__doc__, re.M))
    assert list(in_readme) == ["0", "I", "II", "III", "IV"] and in_doc == in_readme
    assert "cuatro actos y un *encore*" in machine.__doc__ and "tres actos" not in machine.__doc__


# ------------------------------------------------------------------ misma familia: argumentos de `init` que se ignoraban
def test_init_keeps_the_user_and_the_doc_level_without_bare(tmp_path):
    """`init --yes --user Ana --doc-level detallado` dejaba el nombre vacío y el nivel «completo»: los dos argumentos
    solo valían con `--bare`."""
    root = prepared(tmp_path, "ana", "--user", "Ana", "--doc-level", "detallado")
    assert (state(root)["user_name"], state(root)["doc_level"]) == ("Ana", "detallado")
    assert state(prepared(tmp_path, "nada"))["doc_level"] == "completo"                    # sin pedirlo: como antes
    assert state(prepared(tmp_path, "nivel", "--level", "ligero", "--doc-level", "detallado"))["doc_level"] == "esencial"
    bare = sub(tmp_path, "solo")
    assert run_cli(bare, "init", "--bare") == 0 and state(bare)["doc_level"] == "esencial"  # con --bare: como antes


def test_agents_doctor_does_not_approve_a_folder_without_agents(tmp_path, capsys):
    """`agents doctor --agents-root /no/existe` respondía «0 agentes · ✓ invariantes íntegras» con código 0."""
    assert run_cli(tmp_path, "agents", "doctor", "--agents-root", str(tmp_path / "no-existe")) == 1
    out = capsys.readouterr().out
    assert "✗ No encuentro la carpeta de agentes: " in out and "íntegras" not in out and "No cambié nada" not in out
    assert run_cli(tmp_path, "agents", "doctor") == 0 and "✓ invariantes íntegras" in capsys.readouterr().out
