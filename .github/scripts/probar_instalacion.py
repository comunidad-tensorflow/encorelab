"""Prueba de humo de una instalación real de EncoreLab (la corre CI en Linux, macOS y Windows).

No importa el paquete: usa el comando `encorelab` que quedó en el PATH, igual que una persona y que el hook de
Claude Code. Uso: python probar_instalacion.py <versión esperada>
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def run(args, cwd=None, stdin="", shell=False, check=True):
    r = subprocess.run(args, cwd=cwd, input=stdin, shell=shell, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    shown = args if isinstance(args, str) else " ".join(args)
    print(f"$ {shown}  -> {r.returncode}")
    if check and r.returncode != 0:
        print(r.stdout)
        print(r.stderr)
        raise SystemExit(f"fallo: {shown}")
    return r


def git_bash():
    """La ruta completa de Git Bash en Windows, o None si no está.

    Se busca a partir de `git` (Git para Windows trae `bin\\bash.exe` junto a `cmd\\git.exe`), que es también donde lo
    busca Claude Code. Nunca vale un `bash.exe` de la carpeta de Windows ni de WindowsApps: esos son el lanzador de
    WSL, y con un nombre a secas (`bash`) Windows encuentra ese primero, antes de mirar el PATH.
    """
    candidates = []
    git = shutil.which("git")
    if git:
        for parent in Path(git).resolve().parents:
            candidates.append(parent / "bin" / "bash.exe")
    for var in ("ProgramFiles", "ProgramW6432", "ProgramFiles(x86)", "LocalAppData"):
        base = os.environ.get(var)
        if base:
            candidates.append(Path(base) / ("Programs" if var == "LocalAppData" else "") / "Git" / "bin" / "bash.exe")
    found = shutil.which("bash")
    if found:
        candidates.append(Path(found))
    windows = os.path.normcase(os.environ.get("SystemRoot") or r"C:\Windows").rstrip("\\/") + os.sep
    for candidate in candidates:
        where = os.path.normcase(str(candidate))
        if candidate.is_file() and not where.startswith(windows) and (os.sep + "windowsapps" + os.sep) not in where.lower():
            return str(candidate)
    return None


def main():
    # En Windows la salida de este script va a una tubería en cp1252: sin esto, mostrar el error de un comando
    # (con tildes y símbolos) fallaría al imprimirlo y se perdería el diagnóstico.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    expected = sys.argv[1] if len(sys.argv) > 1 else ""
    exe = shutil.which("encorelab")
    assert exe, "el comando encorelab no está en el PATH"
    print("encorelab en", exe)

    version = run(["encorelab", "--version"]).stdout.strip()
    assert not expected or expected in version, f"esperaba {expected}, hay {version}"

    home = Path.home()
    status = json.loads(run(["encorelab", "setup", "--status", "--json"]).stdout)
    assert status["installed"] and status["current"], status
    for base in (home / ".claude" / "skills", home / ".agents" / "skills"):
        for door in ("encorelab", "encoreauto", "encoreidea"):
            assert (base / door / "SKILL.md").is_file(), f"falta {base / door}"

    project = Path(tempfile.mkdtemp(prefix="proyecto con espacios ")).resolve()
    (project / "src").mkdir()
    (project / "src" / "legado.js").write_text("function total(a, b) { return a + b }\n", encoding="utf-8")

    # Sin terminal interactiva (un agente, CI, Git Bash): init deja el proyecto completo.
    run(["encorelab", "init", "--primary", "claude"], cwd=project)
    for rel in (".encorelab/state.json", ".claude/skills/encorelab/SKILL.md", ".claude/skills/encore-dba/SKILL.md",
                ".claude/settings.json", "CLAUDE.md"):
        assert (project / rel).is_file(), f"falta {rel}"
    hook = json.loads((project / ".claude" / "settings.json").read_text(encoding="utf-8"))["hooks"]["PreToolUse"][0]
    command = hook["hooks"][0]["command"]
    assert "AskUserQuestion" in hook["matcher"], hook

    def event(tool, tool_input):
        return json.dumps({"hook_event_name": "PreToolUse", "tool_name": tool, "cwd": str(project), "tool_input": tool_input})

    outside = event("Write", {"file_path": str(project / "src" / "legado.js"), "content": "x"})
    inside = event("Write", {"file_path": str(project / "_encore_sdd" / "notas.md"), "content": "x"})
    ask = event("AskUserQuestion", {"questions": [{"question": "¿Cuántas filas tiene la tabla pedidos?"}]})

    # El hook se ejecuta como lo hace Claude Code: el texto del comando en una shell.
    shells = [("shell del sistema", lambda: {"args": command, "shell": True})]
    if os.name == "nt":
        shells.append(("PowerShell", lambda: {"args": ["powershell", "-NoProfile", "-Command", command]}))
        bash = git_bash()
        if bash:
            print("Git Bash en", bash)
            shells.append(("Git Bash", lambda: {"args": [bash, "-c", command]}))
        elif os.environ.get("CI"):
            # Es la shell con la que Claude Code corre el hook en Windows: en CI no se puede dar por probada sin correrla.
            raise SystemExit("no encuentro Git Bash en este Windows y en CI el hook se tiene que probar con él")
        else:
            print("sin Git Bash: el hook no se prueba con él")
    else:
        shells.append(("sh", lambda: {"args": ["sh", "-c", command]}))

    def hook_says(kind, payload):
        r = run(cwd=project, stdin=payload, **kind())
        return r.stdout

    for name, kind in shells:
        print("hook con", name)
        assert '"deny"' in hook_says(kind, outside), "debía bloquear la escritura sobre el código original"
        assert '"deny"' not in hook_says(kind, inside), "debía permitir escribir en _encore_sdd/"
        assert '"deny"' not in hook_says(kind, ask), "en paso a paso el agente sí puede preguntar"

    run(["encorelab", "mode", "piloto"], cwd=project)
    for name, kind in shells:
        assert '"deny"' in hook_says(kind, ask), f"en piloto automático no se pregunta ({name})"
    run(["encorelab", "decide", "add", "--question", "¿Cuántas filas tiene la tabla pedidos?",
         "--option", "menos de un millón", "--option", "más de diez millones", "--chosen", "más de diez millones",
         "--why", "dimensionar para el caso grande no deja corta la base nueva y cumple el objetivo", "--impact", "medio"],
        cwd=project)
    report = project / "_encore_sdd" / "memoria" / "decisiones-piloto.md"
    assert report.is_file() and "pedidos" in report.read_text(encoding="utf-8")

    # La salida con tildes y símbolos se puede guardar en un archivo en cualquier shell.
    for cmd in ("encorelab resume", "encorelab doctor", "encorelab decide list", "encorelab agents list"):
        out = project / "salida.txt"
        run(f"{cmd} > salida.txt", cwd=project, shell=True)
        assert out.stat().st_size > 0

    env = json.loads(run(["encorelab", "doctor", "--json"], cwd=project).stdout)["environment"]
    assert env["command"] and env["setup"]["installed"], env
    run(["encorelab", "update"], cwd=project)
    run(["encorelab", "agents", "doctor"], cwd=project)

    run(["encorelab", "setup", "--uninstall"])
    assert not (home / ".claude" / "skills" / "encorelab").exists()
    run(["encorelab", "setup"])                       # y se puede volver a instalar
    assert (home / ".claude" / "skills" / "encorelab" / "SKILL.md").is_file()
    print("OK: instalación real verificada en", sys.platform)


if __name__ == "__main__":
    main()
