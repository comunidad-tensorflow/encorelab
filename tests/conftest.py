import shutil
from pathlib import Path

import pytest

FIXTURE = Path(__file__).parent / "fixtures" / "legacy-shop"


@pytest.fixture
def legacy(tmp_path: Path) -> Path:
    """Copia del repositorio legado de prueba en un directorio temporal."""
    dst = tmp_path / "legacy-shop"
    shutil.copytree(FIXTURE, dst)
    return dst


def run_cli(root: Path, *args: str) -> int:
    from encorelab.cli import main
    return main(["--root", str(root), *args])
