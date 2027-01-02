"""El Bodeguero: lo que el kernel puede saber de la base de datos sin conectarse a ella.

Nunca abre una conexión ni lee datos: trabaja solo con archivos (código, configuración, DDL, migraciones y lo que
la persona deje en ``<output>/inputs/db/``, idealmente un volcado **solo de estructura**).

- ``detect_engines``  motores y ORMs que usa el sistema, con la primera evidencia ``ruta:línea``.
- ``parse_ddl``       tablas, columnas, claves, índices y objetos (vistas, triggers, procedimientos) desde SQL.
- ``lint``            problemas típicos de modelado, con severidad y cómo se corrige.
- ``run``             escribe ``.encorelab/db-legacy.json`` (o ``db-target.json``) y ``<output>/datos/esquema-detectado.md``
                      (o ``esquema-nuevo.md``), con un diagrama Mermaid y lo que falta pedirle a la persona.
- ``gate_reasons``    compuertas: ``legacy`` exige el escaneo; ``target`` exige que cada tabla antigua tenga destino
                      en ``<output>/datos/mapeo.json``; ``build`` (en la entrega) exige el esquema nuevo sin hallazgos altos abiertos.
"""
from __future__ import annotations

import codecs
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

from . import DEFAULT_NEXT, DEFAULT_OUTPUT, ENCORE_DIR
from .brief import normalize_target_path
from .security import severity_name
from .state import machine
from .state.machine import decides_alone, effective_mode, work_mode
from .idioma import constantes, texto

_K = constantes(globals(), "db")

SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "env", "__pycache__", ".pytest_cache", "dist", "build",
             ".mypy_cache", ".tox", ".idea", ".vscode", "vendor", "coverage", ".next", ".nuxt", ".claude", ".agents",
             ".codex", ".gemini", ENCORE_DIR}
TEXT_EXT = {".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".java", ".kt", ".cs", ".go", ".rb", ".php", ".rs",
            ".sql", ".yml", ".yaml", ".json", ".toml", ".ini", ".cfg", ".conf", ".env", ".properties", ".xml",
            ".prisma", ".gradle", ".csproj", ".config", ".txt", ".exs", ".ex", ".scala"}
MAX_BYTES = 1_000_000
ACTIONS = ("migrar", "transformar", "fusionar", "dividir", "descartar")
SEVERITIES = ("alta", "media", "baja")
# Cómo se muestra cada familia de motores. Se guarda la clave.
FAMILY_NAME = _K("FAMILY_NAME", lambda: {
    "relacional": texto("db.family_name.relacional"),
    "documental": texto("db.family_name.documental"),
    "clave-valor": texto("db.family_name.clave_valor"),
    "busqueda": texto("db.family_name.busqueda"),
    "vectorial": texto("db.family_name.vectorial"),
    "analitica": texto("db.family_name.analitica"),
    "grafos": texto("db.family_name.grafos"),
})


def family_name(family):
    """Cómo se muestra una familia de motores. Una que no se conoce sale tal cual."""
    return FAMILY_NAME.get(family, family) if isinstance(family, str) else family


# familia, motor, patrón (sobre el texto de archivos de código, configuración y manifiestos)
ENGINES = [
    ("relacional", "postgresql", r"\b(?:psycopg2?|asyncpg|pg8000|org\.postgresql|npgsql|jdbc:postgresql|PostgreSQL)\b|postgres(?:ql)?://|\"pg\"\s*:"),
    ("relacional", "mysql", r"\b(?:pymysql|mysqlclient|mysql2|mysql-connector|jdbc:mysql|mysql://|mariadb|MySqlConnector)\b"),
    ("relacional", "sqlserver", r"\b(?:mssql|tedious|pyodbc|System\.Data\.SqlClient|Microsoft\.Data\.SqlClient|jdbc:sqlserver|UseSqlServer)\b"),
    ("relacional", "oracle", r"\b(?:cx_Oracle|oracledb|ojdbc\d*|jdbc:oracle|Oracle\.ManagedDataAccess)\b"),
    ("relacional", "sqlite", r"\b(?:sqlite3?|better-sqlite3|UseSqlite|jdbc:sqlite)\b"),
    ("documental", "mongodb", r"\b(?:mongoose|pymongo|motor\.motor_asyncio|MongoClient|spring-data-mongodb)\b|mongodb(?:\+srv)?://"),
    ("documental", "dynamodb", r"\b(?:dynamodb|DynamoDBClient)\b"),
    ("documental", "firestore", r"\b(?:firestore|firebase-admin)\b"),
    ("clave-valor", "redis", r"\b(?:ioredis|redis-py|StackExchange\.Redis|import redis|from redis)\b|redis://|\"redis\"\s*:"),
    ("busqueda", "elasticsearch", r"\b(?:elasticsearch|opensearch)\b"),
    ("vectorial", "pgvector", r"\b(?:pgvector|vector\(\d+\))"),
    ("vectorial", "pinecone", r"\bpinecone\b"),
    ("vectorial", "qdrant", r"\bqdrant\b"),
    ("vectorial", "chroma", r"\bchromadb\b"),
    ("vectorial", "weaviate", r"\bweaviate\b"),
    ("vectorial", "milvus", r"\b(?:pymilvus|milvus)\b"),
    ("vectorial", "faiss", r"\bfaiss\b"),
    ("analitica", "bigquery", r"\bbigquery\b"),
    ("analitica", "snowflake", r"\bsnowflake-(?:connector|sdk)|snowflake\.connector\b"),
    ("analitica", "clickhouse", r"\bclickhouse\b"),
    ("analitica", "duckdb", r"\bduckdb\b"),
    ("grafos", "neo4j", r"\bneo4j\b|bolt://"),
]
ORMS = [
    ("prisma", r"(?:@prisma/client|\bdatasource\s+db\b)"), ("sequelize", r"\bsequelize\b"), ("typeorm", r"\btypeorm\b"),
    ("knex", r"\bknex\b"), ("sqlalchemy", r"\bsqlalchemy\b"), ("django-orm", r"\bdjango\.db\b"),
    ("alembic", r"\balembic\b"), ("hibernate/jpa", r"\b(?:hibernate|javax\.persistence|jakarta\.persistence)\b"),
    ("entity-framework", r"\b(?:EntityFrameworkCore|DbContext)\b"), ("eloquent", r"\bIlluminate\\Database\b"),
    ("activerecord", r"\bActiveRecord::"), ("flyway", r"\bflyway\b"), ("liquibase", r"\bliquibase\b"),
    ("drizzle", r"\bdrizzle-orm\b"), ("gorm", r"\bgorm\.io\b"),
]
_ENG_RX = [(fam, name, re.compile(rx, re.I)) for fam, name, rx in ENGINES]
_ORM_RX = [(name, re.compile(rx, re.I)) for name, rx in ORMS]

# Los nombres de columna son del sistema que se revisa, no del idioma en que se usa EncoreLab: un equipo que trabaja
# en español puede traer un sistema brasileño. Por eso estas listas juntan español, inglés y portugués, valen siempre
# enteras y no van en ``locales/``. Los nombres con tilde, ñ o ç no se reconocen: en un esquema casi nunca los llevan.
# «preco» no cuenta donde empieza otra palabra: «precondition», «preconfig», «precomputed», «precommit»
MONEY = re.compile(r"(price|precio|preco(?!n[cdf]|mp|mm)|amount|monto|montante|quantia|total|saldo|balance|importe|costo|cost"
                   r"|custo(?![dm])|valor)", re.I)
# Dato personal o sensible, por el nombre de la columna: ver ``is_sensitive``. Estas valen en cualquier parte del
# nombre, también pegadas a otra palabra: «passwordhash», «fechanacimiento», «diagnostico», «novasenha», «dt_nasc».
# «senha» no cuenta dentro de «resenha» ni de «desenha»
SENSITIVE = re.compile(r"(password|passwd|contrasena|(?<![dr]e)senha|clave|token|segredo|cedula|email|correo|phone|telefono|"
                       r"telefone|celular|tarjeta|cartao|cuenta|birth|nacimiento|nasc|address|endereco|diagnos|saude)", re.I)
_LETTER = r"[^\W\d_]"
# Estas se buscan con el nombre ya separado en palabras, porque un trozo suyo aparece dentro de otras:
# - «rut», «dni», «ssn», «curp», «iban», «cpf» y «cnpj» valen solo como palabra completa: «valor_bruto», «ruta»,
#   «midnight» y «classname» no son un dato personal. Lo mismo «rg», «pwd», «dob», «conta», «account» y «mobile»
#   (``_WHOLE``): «rgb», «contador», «contagem» y «accounting» se juzgan por sus otras palabras. «fone» es el teléfono
#   abreviado («fone_res», «foneCliente»), no un trozo de «microfone» ni de «fonema»;
# - «secret», «card», «direccion» y «salud» valen también pegadas («clientsecret», «creditcard»), menos en palabras
#   que son otra cosa: «secretaria», «discarded», «wildcard», «scorecard», «cardinality», «redireccion», «saludo»
_CODES = "rut|dni|ssn|curp|iban|cpf|cnpj"
_WHOLE = "rg|pwd|dob|conta|account|mobile|fone"             # nunca pegadas: son trozos de muchas palabras («cargo», «org»)
SENSITIVE_WORD = re.compile(
    rf"(?<!{_LETTER})(?:{_CODES}|{_WHOLE})s?(?!{_LETTER})|secret(?!ar)"
    rf"|(?<!dis)(?<!wild)(?<!wild_)(?<!score)(?<!score_)card(?!inal)"
    rf"|(?<!(?<!{_LETTER})re)direccion|salud(?!os?(?!{_LETTER})|able)", re.I)
# donde empieza una palabra sin separador: «clienteRut», «RUTCliente»
_WORD_START = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")
# el otro paso de mayúscula: la sigla entera en mayúsculas y la palabra que sigue en minúsculas, «RUTcliente»
_CODE_THEN_WORD = re.compile(rf"(?<![A-Z])(?:{_CODES.upper()})(?=[a-z])")
# el código pegado a otra palabra sin nada que los separe, como en el volcado de un sistema antiguo: «rutcliente»,
# «RUTCLIENTE», «nrorut», «numdni». Vale al final de la palabra, y al principio si lo que sigue no la vuelve otra:
# tras «rut» tiene que venir una consonante («ruta» y «rutina» no cuentan). «iban» no entra: «escriban», «reciban»
_CODE_GLUED = re.compile(rf"(?<!{_LETTER})(?:rut(?=[b-df-hj-np-tv-z])|(?:dni|ssn|curp|cpf|cnpj)(?={_LETTER}))"
                         rf"|(?<={_LETTER})(?:rut|dni|ssn|curp|cpf|cnpj)(?!{_LETTER})", re.I)
_CAMEL = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")          # para esa regla, solo el paso de minúscula a mayúscula separa
# La fecha de alta o de cambio de una fila. En portugués suele ir como «data_» o «dt_» y el hecho: «dt_criacao»,
# «data_alteracao», «dt_inclusao», «data_cadastro», «data_ultima_alteracao». En inglés, además del participio:
# «creation_date», «create_time», «update_time», «last_update_date», «inserted_at», «changed_at»
TIMESTAMP = re.compile(r"(created|updated|modified|creado|actualizado|modificado|fecha_?crea|criado|atualizado|alterado"
                       r"|(?:data|dt)_?(?:ult(?:ima)?_?)?(?:cria|atualiza|altera|inclus|cadastr|modific)"
                       r"|(?<!re)creation|(?:create|update)_?(?:date(?:time)?|time(?:stamp)?|dt|ts)(?![a-z])"
                       r"|(?:inserted|changed)_?(?:at|on)(?![a-z])|last_?(?:update|modif))", re.I)


def is_sensitive(column: str) -> bool:
    """¿El nombre de la columna habla de un dato personal o sensible?

    Las palabras de un nombre las separa un guion, un guion bajo, un número o un cambio de mayúscula («clienteRut»,
    «RUTcliente»): «rut», «RUT_CLIENTE» y «clienteRut» cuentan; «valor_bruto», «ruta» y «brutos» no. Un código pegado
    al principio o al final de otra palabra también cuenta («rutcliente», «nrorut»): ver ``_CODE_GLUED``.
    """
    name = str(column or "")
    words = _WORD_START.sub("_", name)
    return bool(SENSITIVE.search(name) or SENSITIVE_WORD.search(words) or _CODE_THEN_WORD.search(name)
                or _CODE_GLUED.search(_CAMEL.sub("_", name)))


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _utf16_without_bom(data: bytes) -> str | None:
    """Reconoce UTF-16 sin BOM por la posición de los bytes nulos, o devuelve None.

    El SQL es casi todo ASCII, y en UTF-16 cada carácter ASCII lleva un byte nulo: el segundo de cada par en
    little-endian, el primero en big-endian. La regla mira los primeros 4096 bytes y exige que al menos el 30 % de
    los pares tenga el nulo en un lado y que el otro lado casi no tenga (2 % o menos). Un archivo en UTF-8, Latin-1
    o Windows-1252 no tiene ningún byte nulo, así que nunca cumple la regla.
    """
    head = data[:4096]
    head = head[:len(head) - len(head) % 2]
    pairs = len(head) // 2
    if pairs < 2 or b"\x00" not in head:
        return None
    first, second = head[0::2].count(0), head[1::2].count(0)
    if second * 10 >= pairs * 3 and first * 50 <= pairs:
        return "utf-16-le"
    if first * 10 >= pairs * 3 and second * 50 <= pairs:
        return "utf-16-be"
    return None


def decode_text(data: bytes) -> str:
    """Bytes de un archivo de texto → ``str``, sin suponer que todo viene en UTF-8.

    En Windows un volcado o un manifiesto llega a menudo en otra codificación: ``>`` en PowerShell 5.1 y los scripts
    de SSMS escriben UTF-16 con BOM, varios editores anteponen el BOM de UTF-8 y las herramientas antiguas guardan
    en Windows-1252. Orden: BOM (UTF-8, UTF-32, UTF-16), UTF-16 sin BOM (``_utf16_without_bom``) y UTF-8. Si los
    bytes no son UTF-8 válido, se leen como Windows-1252, salvo que los caracteres no ASCII bien formados superen a
    los bytes inválidos (un archivo UTF-8 con algún byte dañado), que se sigue leyendo como UTF-8.
    Los saltos ``\\r\\n`` y ``\\r`` salen como ``\\n``, igual que al leer en modo texto.
    """
    if data.startswith(codecs.BOM_UTF8):
        text = data[len(codecs.BOM_UTF8):].decode("utf-8", errors="replace")
    elif data.startswith((codecs.BOM_UTF32_LE, codecs.BOM_UTF32_BE)):     # antes que UTF-16: FF FE 00 00 empieza igual
        text = data.decode("utf-32", errors="replace")
    elif data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        text = data.decode("utf-16", errors="replace")
    else:
        enc = _utf16_without_bom(data)
        if enc:
            text = data.decode(enc, errors="replace")
        else:
            try:
                text = data.decode("utf-8")
            except UnicodeDecodeError:
                text = data.decode("utf-8", errors="replace")
                bad = text.count("\ufffd")
                good = len(text) - len(text.encode("ascii", errors="ignore")) - bad
                if bad >= good:
                    text = data.decode("cp1252", errors="replace")
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _read_json(p: Path):
    """JSON del proyecto o None. Tolera el BOM que dejan algunos editores de Windows (``mapeo.json`` lo edita una persona)."""
    try:
        return json.loads(decode_text(p.read_bytes()))
    except (OSError, ValueError):
        return None


def _walk(base: Path):
    for dirpath, dirnames, filenames in os.walk(base):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith("_encore")]
        for fn in sorted(filenames):
            p = Path(dirpath) / fn
            if p.suffix.lower() in TEXT_EXT or fn in ("Dockerfile", "docker-compose.yml", "Gemfile", "go.mod") or fn.startswith(".env"):
                try:
                    if p.stat().st_size <= MAX_BYTES:
                        yield p
                except OSError:
                    continue


def _text(p: Path) -> str:
    try:
        return decode_text(p.read_bytes())
    except OSError:
        return ""


# ------------------------------------------------------------------ motores
def detect_engines(base: str | os.PathLike, extra: list[Path] | None = None) -> dict:
    base = Path(base)
    engines: dict[str, dict] = {}
    orms: dict[str, dict] = {}
    files = list(_walk(base)) + [p for p in (extra or []) if p.is_file()]
    for p in files:
        try:
            rel = p.relative_to(base).as_posix()
        except ValueError:
            rel = p.as_posix()
        if p.name.endswith((".db", ".sqlite", ".sqlite3")):
            engines.setdefault("sqlite", {"family": "relacional", "evidence": rel, "files": 0})["files"] += 1
        for i, line in enumerate(_text(p).split("\n"), 1):   # solo «\n»: splitlines() también corta en U+2028 o salto de página
            if len(line) > 2000:
                continue
            for fam, name, rx in _ENG_RX:
                if rx.search(line):
                    e = engines.setdefault(name, {"family": fam, "evidence": f"{rel}:{i}", "files": 0})
                    e.setdefault("_seen", set()).add(rel)
            for name, rx in _ORM_RX:
                if rx.search(line):
                    o = orms.setdefault(name, {"evidence": f"{rel}:{i}", "files": 0})
                    o.setdefault("_seen", set()).add(rel)
    for d in (engines, orms):
        for v in d.values():
            v["files"] = max(v.get("files", 0), len(v.pop("_seen", ())))
    if "pgvector" in engines:
        engines.setdefault("postgresql", {"family": "relacional", "evidence": engines["pgvector"]["evidence"], "files": 1})
    return {"engines": engines, "orms": orms}


# ---------------------------------------------------------------------- DDL
_COMMENT = re.compile(r"--[^\n]*|/\*.*?\*/", re.S)
_CREATE_TABLE = re.compile(r"CREATE\s+(?:GLOBAL\s+|LOCAL\s+)?(?:TEMP(?:ORARY)?\s+)?TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?([\w\".`\[\]]+)\s*\(", re.I)
_CREATE_INDEX = re.compile(r"CREATE\s+(UNIQUE\s+)?(?:CLUSTERED\s+|NONCLUSTERED\s+)?INDEX\s+(?:CONCURRENTLY\s+)?(?:IF\s+NOT\s+EXISTS\s+)?([\w\".`\[\]]+)?\s*ON\s+([\w\".`\[\]]+)\s*(?:USING\s+\w+\s*)?\(([^)]*)\)", re.I)
_ALTER_FK = re.compile(r"ALTER\s+TABLE\s+(?:ONLY\s+)?([\w\".`\[\]]+)\s+ADD\s+(?:CONSTRAINT\s+[\w\".`\[\]]+\s+)?(FOREIGN\s+KEY|PRIMARY\s+KEY)\s*\(([^)]*)\)(?:\s*REFERENCES\s+([\w\".`\[\]]+)\s*\(([^)]*)\))?", re.I)
_OBJECTS = re.compile(r"CREATE\s+(?:OR\s+REPLACE\s+)?(?:DEFINER\s*=\s*\S+\s+)?(MATERIALIZED\s+VIEW|VIEW|TRIGGER|PROCEDURE|FUNCTION|SEQUENCE)\s+(?:IF\s+NOT\s+EXISTS\s+)?([\w\".`\[\]]+)", re.I)


def _written(s: str) -> str:
    """El identificador como está escrito en el volcado, sin comillas ni esquema."""
    s = s.strip().strip('"`[]')
    s = re.sub(r'["`\[\]]', "", s)
    return s.split(".")[-1]


def _name(s: str) -> str:
    return _written(s).lower()


def _cols(s: str) -> list[str]:
    return [_name(c.split()[0]) for c in s.split(",") if c.strip()]


def _split_top(body: str) -> list[str]:
    parts, depth, cur = [], 0, []
    for ch in body:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append("".join(cur)); cur = []
        else:
            cur.append(ch)
    if "".join(cur).strip():
        parts.append("".join(cur))
    return [p.strip() for p in parts if p.strip()]


def _body(sql: str, start: int) -> tuple[str, int]:
    depth, i = 1, start
    while i < len(sql) and depth:
        if sql[i] == "(":
            depth += 1
        elif sql[i] == ")":
            depth -= 1
        i += 1
    return sql[start:i - 1], i


def parse_ddl(sql: str, source: str = "") -> dict:
    sql = _COMMENT.sub(" ", sql)
    tables: dict[str, dict] = {}
    for m in _CREATE_TABLE.finditer(sql):
        name = _name(m.group(1))
        body, _ = _body(sql, m.end())
        t = tables.setdefault(name, {"columns": [], "pk": [], "fks": [], "indexes": [], "unique": [], "source": source})
        for part in _split_top(body):
            up = part.upper()
            first = part.split()[0].upper() if part.split() else ""
            if first in ("PRIMARY", "CONSTRAINT", "FOREIGN", "UNIQUE", "CHECK", "INDEX", "KEY", "EXCLUDE") and not (first == "KEY" and "(" not in part[:6]):
                pk = re.search(r"PRIMARY\s+KEY\s*(?:\w+\s*)?\(([^)]*)\)", part, re.I)
                if pk:
                    t["pk"] = _cols(pk.group(1))
                fk = re.search(r"FOREIGN\s+KEY\s*\(([^)]*)\)\s*REFERENCES\s+([\w\".`\[\]]+)\s*(?:\(([^)]*)\))?", part, re.I)
                if fk:
                    t["fks"].append({"columns": _cols(fk.group(1)), "ref_table": _name(fk.group(2)),
                                     "ref_columns": _cols(fk.group(3) or "")})
                uq = re.search(r"UNIQUE\s*(?:KEY\s*)?(?:\w+\s*)?\(([^)]*)\)", part, re.I)
                if uq:
                    t["unique"].append(_cols(uq.group(1)))
                ix = re.match(r"(?:UNIQUE\s+)?(?:INDEX|KEY)\s+[\w\"`]*\s*\(([^)]*)\)", part, re.I)
                if ix:
                    t["indexes"].append(_cols(ix.group(1)))
                continue
            tok = part.split()
            col = {"name": _name(tok[0]), "type": (tok[1] if len(tok) > 1 else "").lower(),
                   "nullable": "NOT NULL" not in up and "PRIMARY KEY" not in up,
                   "default": bool(re.search(r"\bDEFAULT\b", up)), "unique": "UNIQUE" in up}
            mtype = re.match(r"\s*\S+\s+([\w ]+?(?:\([^)]*\))?)(?=\s+(?:NOT|NULL|PRIMARY|REFERENCES|DEFAULT|UNIQUE|CHECK|AUTO_INCREMENT|IDENTITY|GENERATED|COLLATE|CONSTRAINT)\b|\s*$)", part, re.I)
            if mtype:
                col["type"] = mtype.group(1).strip().lower()
            written = _written(tok[0])
            if written not in (written.lower(), written.upper()):
                col["written"] = written           # «clienteRut»: sus mayúsculas dicen dónde empieza cada palabra
            t["columns"].append(col)
            if "PRIMARY KEY" in up:
                t["pk"] = [col["name"]]
            ref = re.search(r"REFERENCES\s+([\w\".`\[\]]+)\s*(?:\(([^)]*)\))?", part, re.I)
            if ref:
                t["fks"].append({"columns": [col["name"]], "ref_table": _name(ref.group(1)), "ref_columns": _cols(ref.group(2) or "")})
            if col["unique"]:
                t["unique"].append([col["name"]])
    for m in _CREATE_INDEX.finditer(sql):
        tname = _name(m.group(3))
        t = tables.setdefault(tname, {"columns": [], "pk": [], "fks": [], "indexes": [], "unique": [], "source": source, "partial": True})
        cols = _cols(m.group(4))
        t["indexes"].append(cols)
        if m.group(1):
            t["unique"].append(cols)
    for m in _ALTER_FK.finditer(sql):
        tname = _name(m.group(1))
        t = tables.setdefault(tname, {"columns": [], "pk": [], "fks": [], "indexes": [], "unique": [], "source": source, "partial": True})
        if m.group(2).upper().startswith("PRIMARY"):
            t["pk"] = _cols(m.group(3))
        else:
            t["fks"].append({"columns": _cols(m.group(3)), "ref_table": _name(m.group(4) or ""), "ref_columns": _cols(m.group(5) or "")})
    objects: dict[str, list[str]] = {}
    for m in _OBJECTS.finditer(sql):
        kind = re.sub(r"\s+", "_", m.group(1).lower())
        objects.setdefault(kind, []).append(_name(m.group(2)))
    return {"tables": tables, "objects": objects}


def _merge(into: dict, part: dict) -> None:
    for name, t in part["tables"].items():
        cur = into["tables"].get(name)
        if cur is None or (cur.get("partial") and not t.get("partial")):
            if cur:  # conservar índices y claves agregadas por ALTER/CREATE INDEX
                t["indexes"] += cur["indexes"]; t["fks"] += cur["fks"]; t["unique"] += cur["unique"]
                t["pk"] = t["pk"] or cur["pk"]
            into["tables"][name] = t
        else:
            cur["indexes"] += t["indexes"]; cur["fks"] += t["fks"]; cur["unique"] += t["unique"]
            cur["pk"] = cur["pk"] or t["pk"]
    for k, v in part["objects"].items():
        into["objects"].setdefault(k, []).extend(v)


def schema_files(base: Path, extra_dirs: list[Path]) -> list[Path]:
    out = [p for p in _walk(base) if p.suffix.lower() == ".sql"]
    for d in extra_dirs:
        if d.is_dir():
            out += [p for p in sorted(d.rglob("*")) if p.is_file() and p.suffix.lower() in (".sql", ".ddl", ".txt")]
    return list(dict.fromkeys(out))


# --------------------------------------------------------------------- lint
def _fid(rule: str, table: str, col: str = "") -> str:
    return f"D-{rule.split('-', 1)[1].lower()}-{table}" + (f".{col}" if col else "")


def lint(schema: dict) -> list[dict]:
    f: list[dict] = []
    tables = schema["tables"]

    def add(rule, sev, table, msg, fix, col=""):
        f.append({"id": _fid(rule, table, col), "rule": rule, "severity": sev, "table": table, "column": col or None,
                  "message": msg, "fix": fix})

    for name, t in sorted(tables.items()):
        if t.get("partial") and not t["columns"]:
            continue
        cols = {c["name"]: c for c in t["columns"]}
        if not t["pk"]:
            add("DB-NO-PK", "alta", name, texto("db.lint.tabla_sin_clave_primaria_filas"),
                texto("db.lint.agregar_una_clave_primaria_sustituta"))
        indexed = {tuple(ix[:1]) for ix in t["indexes"] + t["unique"]} | {tuple(t["pk"][:1])}
        for fk in t["fks"]:
            if fk["columns"] and (fk["columns"][0],) not in indexed:
                add("DB-FK-NO-INDEX", "media", name, texto("db.lint.clave_foranea_sin_indice_joins",
                      columns=','.join(fk['columns']), ref_table=fk['ref_table']),
                    texto("db.lint.crear_un_indice_que_empiece"), fk["columns"][0])
            if fk["ref_table"] and fk["ref_table"] not in tables:
                add("DB-FK-UNKNOWN", "baja", name, texto("db.lint.la_clave_foranea_apunta_a", ref_table=fk['ref_table']),
                    texto("db.lint.pedir_el_esquema_completo_o"), fk["columns"][0] if fk["columns"] else "")
        for c in t["columns"]:
            if MONEY.search(c["name"]) and re.match(r"(float|real|double)", c["type"] or ""):
                add("DB-MONEY-FLOAT", "media", name, texto("db.lint.monto_guardado_como_errores_de",
                      name=c['name'], type=c['type']),
                    texto("db.lint.usar_numeric_decimal_con_precision"), c["name"])
            if is_sensitive(c.get("written") or c["name"]):
                add("DB-SENSITIVE", "media", name, texto("db.lint.columna_con_dato_personal_o", name=c['name']),
                    texto("db.lint.clasificarla_minimizarla_cifrarla_o"), c["name"])
        non_pk = [c for c in t["columns"] if c["name"] not in t["pk"]]
        if len(non_pk) >= 3 and all(c["nullable"] for c in non_pk):
            add("DB-ALL-NULLABLE", "baja", name, texto("db.lint.todas_las_columnas_aceptan_null"),
                texto("db.lint.declarar_not_null_en_lo"))
        if len(t["columns"]) > 40:
            add("DB-WIDE-TABLE", "baja", name, texto("db.lint.tabla_con_columnas_probablemente_mezcla",
                  n_columns=len(t['columns'])),
                texto("db.lint.evaluar_dividirla_por_concepto"))
        if t["columns"] and not any(TIMESTAMP.search(c) for c in cols):
            add("DB-NO-AUDIT", "baja", name, texto("db.lint.sin_columnas_de_creacion_o"),
                texto("db.lint.agregar_created_at_updated_at"))
    return f


# ---------------------------------------------------------------------- run
def _output_dir(root: Path) -> Path:
    st = _read_json(root / ENCORE_DIR / "state.json") or {}
    return root / (st.get("output_folder") or DEFAULT_OUTPUT)


def scope_base(root: Path, scope: str) -> Path:
    if scope == "legacy":
        return root
    st = _read_json(root / ENCORE_DIR / "state.json") or {}
    nxt = st.get("next_folder") or DEFAULT_NEXT
    norm, err = normalize_target_path(nxt)     # un state.json de la 1.4 puede traer `apps\nueva`, como se escribió en Windows
    return root / (nxt if err else norm)


def accepted(root: Path) -> dict:
    return _read_json(Path(root) / ENCORE_DIR / "db-accepted.json") or {}


ONLY_PERSON = _K("ONLY_PERSON")


def accept(root: str | os.PathLike, finding_id: str, note: str, by: str = "human") -> dict:
    """Una persona acepta un problema del esquema. Queda escrito quién firmó; un agente no puede firmar."""
    by = "human" if by == "persona" else by        # así se guardaba hasta la 1.4
    if by != "human":
        raise ValueError(ONLY_PERSON)
    if len((note or "").strip()) < 10:
        raise ValueError(texto("db.accept.explica_por_que_se_acepta"))
    root = Path(root)
    acc = accepted(root)
    acc[finding_id] = {"note": note.strip(), "by": by, "at": _now()}
    p = root / ENCORE_DIR / "db-accepted.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(acc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return acc


# Ningún comando usa la redirección `>` ni tuberías: en PowerShell 5.1 `>` escribe UTF-16 y cambia los saltos de línea,
# y `sed`, `sort` o `uniq` no existen en PowerShell ni en cmd. Cada herramienta escribe el archivo por su cuenta, así
# que el mismo texto sirve en PowerShell, cmd y bash. `{schema}` es el archivo del volcado tal como va en el comando
# (entre comillas si la carpeta tiene espacios) y `{dir}` la carpeta de entradas del proyecto.
REQUEST = _K("REQUEST", lambda: {
    "postgresql": (texto("db.request.postgresql.0"),),
    "mysql": (texto("db.request.mysql.0"),),
    "sqlserver": (texto("db.request.sqlserver.0"),),
    "oracle": (texto("db.request.oracle.0"),),
    "sqlite": (texto("db.request.sqlite.0"),),
    "mongodb": (texto("db.request.mongodb.0"),),
    # dos comandos sueltos: cada uno corre igual en PowerShell, cmd y bash
    "redis": ("redis-cli INFO keyspace",
              "redis-cli --scan --count 1000",
              texto("db.request.redis.2")),
    "elasticsearch": (texto("db.request.elasticsearch.0"),),
    "neo4j": ("SHOW CONSTRAINTS · SHOW INDEXES · CALL db.schema.visualization()",),
})
_PLAIN_ARG = re.compile(r"[\w./\-]+\Z")
_NOT_PORTABLE = set("'\"$`%!^&;()")      # ni entre comillas dobles se escriben igual en PowerShell, cmd y bash


def request_lines(name: str, folder: str) -> list[str]:
    """Las líneas `motor: comando` para pedir el volcado de ``name``, con la carpeta de entradas real del proyecto.

    ``folder`` es la carpeta de entradas relativa al proyecto, con «/» (``_encore_sdd/inputs/db``). Si tiene espacios,
    el argumento va entre comillas dobles, que entienden PowerShell, cmd y bash.
    """
    target = f"{folder}/schema.sql"
    extra = []
    if any(ch in _NOT_PORTABLE for ch in target):
        # una carpeta así no se puede escribir igual en las tres consolas: el volcado sale al lado y se mueve
        target = "schema.sql"
        extra = [texto("db.request_lines.despues_mueve_schema_sql_a", folder=folder)]
    plain = bool(_PLAIN_ARG.match(target))
    values = {"dir": folder,
              "schema": target if plain else f'"{target}"',
              "result_file": f"--result-file={target}" if plain else f'"--result-file={target}"',
              "sqlite_file": target if plain else f"'{target}'"}
    lines = [f"{name}: {t.format(**values)}" for t in REQUEST.get(name, ())]
    if extra and any("{schema}" in t or "{result_file}" in t or "{sqlite_file}" in t for t in REQUEST.get(name, ())):
        lines += [f"{name}: {x}" for x in extra]
    return lines


def _rel(root: Path, p: Path) -> str:
    try:
        return p.relative_to(root).as_posix()
    except ValueError:
        return p.as_posix()


_ANY_CREATE_TABLE = re.compile(r"\bCREATE\b[^;()]{0,60}\bTABLE\b", re.I)


def _no_tables_warning(p: Path, rel: str, text: str, part: dict, given: bool) -> str | None:
    """Aviso si un archivo con contenido no aportó ninguna tabla ni objeto, cuando eso no es lo esperable.

    Un ``.sql`` de consultas dentro del repositorio no avisa. Sí avisan el volcado que la persona dejó en
    ``inputs/db/`` (``given``), el archivo que dice CREATE TABLE y no se pudo interpretar, y el que no es texto.
    """
    if not text.strip() or part["tables"] or part["objects"]:
        return None
    if "\x00" in text or text.count("\ufffd") * 20 > len(text):
        return (texto("db.no_tables_warning.no_pude_leerlo_como_texto", rel=rel))
    if p.suffix.lower() in (".sql", ".ddl") and (given or _ANY_CREATE_TABLE.search(text)):
        return (texto("db.no_tables_warning.tiene_contenido_pero_no_reconoci", rel=rel))
    return None


def _mode_title(mode: str) -> str:
    """El nombre del modo sin preguntas como se escribe al empezar una frase: un texto entero por modo."""
    return machine.MODE_TITLE["piloto" if mode == "piloto" else "etapa"]


def run(root: str | os.PathLike, scope: str = "legacy") -> dict:
    root = Path(root)
    out = _output_dir(root)
    base = scope_base(root, scope)
    extra = [out / "inputs" / "db"] if scope == "legacy" else []
    eng = detect_engines(base, [p for d in extra if d.is_dir() for p in d.rglob("*")])
    schema = {"tables": {}, "objects": {}}
    files = schema_files(base, extra) if base.exists() else []
    warnings = []
    for p in files:
        rel = _rel(root, p)
        text = _text(p)
        part = parse_ddl(text, rel)
        _merge(schema, part)
        w = _no_tables_warning(p, rel, text, part, given=any(d in p.parents for d in extra))
        if w:
            warnings.append(w)
    acc = accepted(root)
    findings = lint(schema)
    for x in findings:
        x["accepted"] = x["id"] in acc
    counts = {s: sum(1 for x in findings if x["severity"] == s) for s in SEVERITIES}
    open_high = sum(1 for x in findings if x["severity"] == "alta" and not x["accepted"])
    relational = any(v["family"] == "relacional" for v in eng["engines"].values())
    requests = []
    state = _read_json(root / ENCORE_DIR / "state.json")
    mode = effective_mode(root, state)                   # el modo que rige: el de la ruta a la medida, si manda una
    autopilot = mode != "paso"                           # sin preguntas: piloto automático o etapa autónoma
    inputs = _rel(root, out / "inputs" / "db")           # la carpeta de entradas real: `<output>/inputs/db`
    if scope == "legacy":
        for name in eng["engines"]:
            if name in REQUEST and (not schema["tables"] or eng["engines"][name]["family"] != "relacional"):
                requests += request_lines(name, inputs)
        # La primera línea dice siempre para quién es la lista y qué hacer con ella según el modo: son comandos contra
        # una base real, y sin ese encabezado un agente los ejecutaría o los pediría.
        if (relational or eng["orms"]) and not schema["tables"]:
            requests.insert(0, (
                texto("db.run.no_encontre_el_esquema_en", mode_name=_mode_title(mode)) if autopilot else
                texto("db.run.no_encontre_el_esquema_en_2")))
        elif requests:
            requests.insert(0, (
                texto("db.run.opcional_para_la_persona_despues") if autopilot else
                texto("db.run.pidele_esto_a_la_persona")))
        if requests:        # los comandos escriben ahí el volcado: la carpeta tiene que existir
            extra[0].mkdir(parents=True, exist_ok=True)
    rep = {"schema": f"encorelab.db-{scope}/1", "scope": scope, "scanned_at": _now(),
           "base": _rel(root, base),
           **eng, "schema_files": [p.relative_to(root).as_posix() if p.is_relative_to(root) else p.as_posix() for p in files]
           if hasattr(Path, "is_relative_to") else [str(p) for p in files],
           "tables": schema["tables"], "objects": schema["objects"], "findings": findings, "counts": counts,
           "open_high": open_high, "requests": requests, "inputs_folder": inputs, "warnings": warnings,
           "autopilot": autopilot,
           "ok": open_high == 0 or scope == "legacy"}
    (root / ENCORE_DIR).mkdir(parents=True, exist_ok=True)
    (root / ENCORE_DIR / f"db-{scope}.json").write_text(json.dumps(rep, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    md_dir = out / "datos"
    md_dir.mkdir(parents=True, exist_ok=True)
    md = md_dir / ("esquema-detectado.md" if scope == "legacy" else "esquema-nuevo.md")
    md.write_text(render(rep), encoding="utf-8")
    rep["markdown"] = md.relative_to(root).as_posix()
    return rep


def mermaid(tables: dict, limit: int = 60) -> str:
    lines = ["erDiagram"]
    for name, t in list(sorted(tables.items()))[:limit]:
        if not t["columns"]:
            continue
        lines.append(f"    {name} {{")
        for c in t["columns"][:25]:
            typ = re.sub(r"[^\w]", "_", c["type"] or "col") or "col"
            key = " PK" if c["name"] in t["pk"] else (" FK" if any(c["name"] in fk["columns"] for fk in t["fks"]) else "")
            lines.append(f"        {typ} {c['name']}{key}")
        lines.append("    }")
    for name, t in sorted(tables.items()):
        for fk in t["fks"]:
            if fk["ref_table"]:
                lines.append(f"    {fk['ref_table']} ||--o{{ {name} : \"{','.join(fk['columns'])}\"")
    return "\n".join(lines)


def render(rep: dict) -> str:
    title = texto("db.render.esquema_detectado_del_sistema_actual") if rep["scope"] == "legacy" else texto("db.render.esquema_de_la_version_nueva")
    out = [f"# {title}", "", texto("db.render.generado_por_encorelab_db_sin"),
           texto("db.render.esquema_md_y_diagnostico_md"), ""]
    if rep["engines"]:
        out += [texto("db.render.motores"), "", texto("db.render.motor_familia_primera_evidencia_archivos"),
            "|---|---|---|---|"]
        out += [f"| {k} | {family_name(v['family'])} | `{v['evidence']}` | {v['files']} |" for k, v in sorted(rep["engines"].items())]
        out.append("")
    if rep["orms"]:
        out += [texto("db.render.orm_y_migraciones") + ", ".join(f"{k} (`{v['evidence']}`)" for k,
            v in sorted(rep["orms"].items())), ""]
    t = rep["tables"]
    out += [texto("db.render.tablas", n_t=len(t)), ""]
    if t:
        out += [texto("db.render.tabla_columnas_clave_primaria_claves"), "|---|---|---|---|---|---|"]
        for name, x in sorted(t.items()):
            fks = ", ".join(f"{','.join(f['columns'])}→{f['ref_table']}" for f in x["fks"]) or "—"
            out.append(f"| {name} | {len(x['columns'])} | {', '.join(x['pk']) or texto('db.render.ninguna')} | {fks} | {len(x['indexes'])} | `{x.get('source', '')}` |")
        out += ["", "```mermaid", mermaid(t), "```", ""]
    else:
        out += [texto("db.render.no_hay_ddl_en_los"), ""]
    if rep["objects"]:
        out += [texto("db.render.logica_en_la_base") + " · ".join(f"{k}: {len(v)}" for k,
            v in sorted(rep["objects"].items())), ""]
    if rep["findings"]:
        c = rep["counts"]
        out += [texto("db.render.hallazgos_alta_media_baja", alta=c['alta'], media=c['media'], baja=c['baja']), "",
                texto("db.render.id_severidad_tabla_problema_como"), "|---|---|---|---|---|"]
        out += [f"| {x['id']} | {severity_name(x['severity'])}{texto('db.render.aceptado') if x.get('accepted') else ''} | {x['table']}{'.' + x['column'] if x['column'] else ''} | {x['message']} | {x['fix']} |"
                for x in rep["findings"]]
        out.append("")
    if rep.get("warnings"):
        out += [texto("db.render.avisos"), ""] + [f"- {w}" for w in rep["warnings"]] + [""]
    if rep.get("requests"):
        head, cmds = rep["requests"][0], rep["requests"][1:]      # la primera línea es el encabezado según el modo
        inputs = rep.get("inputs_folder") or f"{DEFAULT_OUTPUT}/inputs/db"
        if rep.get("autopilot"):
            out += [texto("db.render.lo_que_la_persona_puede"), "", head, ""] + [f"- {r}" for r in cmds] + [
                "", texto("db.render.el_ciclo_no_espera_por", inputs=inputs), ""]
        else:
            out += [texto("db.render.lo_que_falta_pedirle_a"), "", head, ""] + [f"- {r}" for r in cmds] + [
                "", texto("db.render.dejalo_en_y_vuelve_a", inputs=inputs), ""]
    return "\n".join(out)


# -------------------------------------------------------------------- gates
def load_map(root: Path) -> tuple[dict | None, list[str]]:
    p = _output_dir(root) / "datos" / "mapeo.json"
    if not p.exists():
        return None, [texto("db.load_map.falta_cada_tabla_antigua_destino", relative_to=p.relative_to(root).as_posix())]
    m = _read_json(p)
    if not isinstance(m, dict) or not isinstance(m.get("tables"), list):
        return None, [texto("db.load_map.datos_mapeo_json_no_es")]
    errs = []
    for i, e in enumerate(m["tables"]):
        act = e.get("action")
        if act not in ACTIONS:
            errs.append(texto("db.load_map.mapeo_action_debe_ser", i=i, legacy=e.get('legacy'), actions=', '.join(ACTIONS)))
        elif act == "descartar" and len(str(e.get("note") or "")) < 10:
            errs.append(texto("db.load_map.mapeo_descartar_una_tabla_exige", i=i, legacy=e.get('legacy')))
        elif act != "descartar" and not e.get("target"):
            errs.append(texto("db.load_map.mapeo_falta_target", i=i, legacy=e.get('legacy')))
    return m, errs


def gate_reasons(root: str | os.PathLike, mode: str) -> list[str]:
    root = Path(root)
    if mode == "legacy":
        return [] if (root / ENCORE_DIR / "db-legacy.json").exists() else \
            [texto("db.gate_reasons.el_bodeguero_falta_el_escaneo")]
    if mode == "target":
        legacy = _read_json(root / ENCORE_DIR / "db-legacy.json") or {}
        tables = set(legacy.get("tables") or {})
        m, errs = load_map(root)
        if m is None:
            return errs if tables else []
        mapped = {str(e.get("legacy") or "").lower() for e in m["tables"]}
        missing = sorted(tables - mapped)
        if missing:
            errs.append(texto("db.gate_reasons.el_bodeguero_tabla_s_del",
                  n_missing=len(missing), missing=', '.join(missing[:8]))
                        + (" …" if len(missing) > 8 else ""))
        return errs
    if mode == "build":
        if not (_output_dir(root) / "datos" / "mapeo.json").exists():
            return []
        rep = _read_json(root / ENCORE_DIR / "db-target.json")
        if rep is None:
            return [texto("db.gate_reasons.el_bodeguero_falta_revisar_el")]
        acc = accepted(root)
        open_high = [x for x in rep.get("findings", []) if x["severity"] == "alta" and x["id"] not in acc]
        if open_high:
            return [texto("db.gate_reasons.el_bodeguero_problema_s_altos", n_open_high=len(open_high))
                    + ", ".join(x["id"] for x in open_high[:5])]
        return []
    raise ValueError(mode)
