"""Mapa extensión → lenguaje y clasificación de archivos (código / test / config / datos)."""
from __future__ import annotations

import re
from pathlib import PurePosixPath

EXT_LANG: dict[str, str] = {
    ".py": "Python", ".pyw": "Python", ".pyi": "Python",
    ".js": "JavaScript", ".mjs": "JavaScript", ".cjs": "JavaScript", ".jsx": "JavaScript",
    ".ts": "TypeScript", ".tsx": "TypeScript", ".mts": "TypeScript", ".cts": "TypeScript",
    ".java": "Java", ".kt": "Kotlin", ".kts": "Kotlin", ".scala": "Scala", ".groovy": "Groovy",
    ".cs": "C#", ".vb": "Visual Basic", ".fs": "F#",
    ".go": "Go", ".rs": "Rust", ".c": "C", ".h": "C", ".cpp": "C++", ".cc": "C++", ".hpp": "C++",
    ".rb": "Ruby", ".php": "PHP", ".pl": "Perl", ".pm": "Perl", ".lua": "Lua",
    ".swift": "Swift", ".m": "Objective-C", ".dart": "Dart", ".ex": "Elixir", ".exs": "Elixir",
    ".erl": "Erlang", ".hs": "Haskell", ".clj": "Clojure", ".r": "R", ".jl": "Julia",
    ".cob": "COBOL", ".cbl": "COBOL", ".cpy": "COBOL", ".rpg": "RPG", ".rpgle": "RPG",
    ".abap": "ABAP", ".pas": "Pascal", ".dpr": "Pascal", ".f": "Fortran", ".f90": "Fortran",
    ".sql": "SQL", ".plsql": "PL/SQL", ".pks": "PL/SQL", ".pkb": "PL/SQL",
    ".sh": "Shell", ".bash": "Shell", ".zsh": "Shell", ".ps1": "PowerShell", ".bat": "Batch",
    ".html": "HTML", ".htm": "HTML", ".css": "CSS", ".scss": "SCSS", ".less": "LESS",
    ".vue": "Vue", ".svelte": "Svelte",
    ".xml": "XML", ".xsl": "XSLT", ".json": "JSON", ".yaml": "YAML", ".yml": "YAML",
    ".toml": "TOML", ".ini": "INI", ".cfg": "INI", ".properties": "Properties", ".env": "Env",
    ".md": "Markdown", ".rst": "reStructuredText", ".txt": "Text",
    ".proto": "Protobuf", ".graphql": "GraphQL", ".gql": "GraphQL", ".tf": "Terraform",
    ".dockerfile": "Dockerfile", ".gradle": "Gradle", ".cmake": "CMake", ".mk": "Make",
}

# Lenguajes que cuentan como "código" para cobertura y módulos.
CODE_LANGS = {
    "Python", "JavaScript", "TypeScript", "Java", "Kotlin", "Scala", "Groovy", "C#",
    "Visual Basic", "F#", "Go", "Rust", "C", "C++", "Ruby", "PHP", "Perl", "Lua", "Swift",
    "Objective-C", "Dart", "Elixir", "Erlang", "Haskell", "Clojure", "R", "Julia", "COBOL",
    "RPG", "ABAP", "Pascal", "Fortran", "SQL", "PL/SQL", "Vue", "Svelte", "Shell", "PowerShell",
}

DOC_LANGS = {"Markdown", "reStructuredText", "Text", "HTML", "CSS", "SCSS", "LESS"}

CONFIG_LANGS = {"JSON", "YAML", "TOML", "INI", "Properties", "Env", "XML", "Terraform", "Gradle", "CMake", "Make"}

SPECIAL_FILES: dict[str, str] = {
    "dockerfile": "Dockerfile", "makefile": "Make", "rakefile": "Ruby", "gemfile": "Ruby",
    "jenkinsfile": "Groovy", "cmakelists.txt": "CMake", "procfile": "Procfile",
}

EXCLUDED_DIRS = {
    ".git", ".hg", ".svn", "node_modules", "bower_components", "vendor", "dist", "build",
    "out", "target", "obj", "coverage", "__pycache__", ".pytest_cache", ".mypy_cache",
    ".tox", ".venv", "venv", "env", ".idea", ".vscode", ".cache", ".next", ".nuxt", ".turbo",
    ".gradle", ".terraform", "Pods", "DerivedData", ".encorelab", ".reversa", "_encore_sdd",
    ".claude", ".agents", ".kiro", ".cursor", ".windsurf", ".amazonq",  # carpetas de los engines, no del legado
    "_reversa_sdd", "_encore_forward", "_reversa_forward", "_encore_docs", "_reversa_docs",
    "_encore_bugs", "_reversa_bugs", "_encore_refactor", "_reversa_refactor",
}

TEST_PATTERNS = [
    re.compile(r"(^|/)(tests?|__tests__|spec|specs|e2e|cypress|features)(/|$)", re.I),
    re.compile(r"(\.|_)(test|spec)\.[a-z]+$", re.I),
    re.compile(r"(^|/)test_[^/]+\.py$", re.I),
    re.compile(r"(^|/)test[-_][^/]+\.[a-z]+$", re.I),
    re.compile(r"(^|/)[^/]+_test\.go$", re.I),
    re.compile(r"(^|/)[^/]+Tests?\.(java|kt|cs|swift)$"),
    re.compile(r"\.feature$", re.I),
]

ENTRY_PATTERNS = [
    (re.compile(r"(^|/)(main|index|app|server|application|bootstrap|program|startup|manage|wsgi|asgi|cli|__main__)\.[a-z]+$", re.I), "app_entry"),
    (re.compile(r"(^|/)(Dockerfile|docker-compose(\.[\w-]+)?\.ya?ml)$", re.I), "container"),
    (re.compile(r"(^|/)\.github/workflows/[^/]+\.ya?ml$"), "ci"),
    (re.compile(r"(^|/)(\.gitlab-ci\.yml|Jenkinsfile|azure-pipelines\.yml|bitbucket-pipelines\.yml|\.circleci/config\.yml)$"), "ci"),
    (re.compile(r"(^|/)(\.env(\.[\w-]+)?|settings\.py|config\.(js|ts|json|ya?ml|toml)|application\.(properties|ya?ml)|appsettings(\.\w+)?\.json)$", re.I), "config"),
    (re.compile(r"(^|/)(routes?|urls)\.[a-z]+$", re.I), "routing"),
    (re.compile(r"^bin/[^/]+$"), "cli_entry"),
    (re.compile(r"(^|/)[^/]*Controller\.[a-z]+$"), "routing"),
]

DB_PATTERNS = [
    (re.compile(r"(^|/)migrations?(/|$)", re.I), "migrations_dir"),
    (re.compile(r"(^|/)(schema\.prisma)$"), "prisma_schema"),
    (re.compile(r"(^|/)(schema|ddl|database|db)[^/]*\.sql$", re.I), "ddl"),
    (re.compile(r"\.sql$", re.I), "sql"),
    (re.compile(r"(^|/)(models?|entities|entity|domain/model)(/|$)", re.I), "orm_models"),
    (re.compile(r"(^|/)(alembic|flyway|liquibase|knex|sequelize|typeorm|hibernate)[^/]*", re.I), "orm_or_migration_tool"),
    (re.compile(r"\.(dbml|erd)$", re.I), "erd"),
    (re.compile(r"\.(dat|idx|isam)$", re.I), "legacy_datafile"),
]

MANIFEST_FILES = {
    "package.json", "requirements.txt", "requirements-dev.txt", "pyproject.toml", "setup.py",
    "Pipfile", "go.mod", "pom.xml", "build.gradle", "build.gradle.kts", "Gemfile", "Cargo.toml",
    "composer.json", "mix.exs", "pubspec.yaml", "Package.swift", "Podfile",
}


def language_of(rel_path: str) -> str | None:
    p = PurePosixPath(rel_path)
    name = p.name.lower()
    if name in SPECIAL_FILES:
        return SPECIAL_FILES[name]
    if name.startswith("dockerfile"):
        return "Dockerfile"
    return EXT_LANG.get(p.suffix.lower())


def is_test_file(rel_path: str) -> bool:
    return any(p.search(rel_path) for p in TEST_PATTERNS)


def is_manifest(rel_path: str) -> bool:
    name = PurePosixPath(rel_path).name
    return name in MANIFEST_FILES or name.endswith(".csproj") or name.endswith(".fsproj")
