"""Stage declared inputs for non-editable Python builds."""

import shutil
from pathlib import Path


def stage_package(root: Path, files: dict[str, str]) -> None:
    for relative, source in files.items():
        dest = root / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        if Path(source).is_dir():
            shutil.copytree(source, dest)
        else:
            shutil.copy(source, dest)
