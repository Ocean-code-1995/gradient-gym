"""Verify the tracked deployment, independent of the developer checkout."""

import io
import subprocess
import sys
import zipfile
from pathlib import Path

from gradient_gym.execution.deployment import bundle


def test_worker_imports_from_reviewed_archive(tmp_path: Path) -> None:
    archive, names = bundle({"stage": "probe"})
    assert archive == bundle({"stage": "probe"})[0]
    assert "src/gradient_gym/execution/hardware.py" not in names
    with zipfile.ZipFile(io.BytesIO(archive)) as package:
        assert not any(Path(name).name.startswith(".env") for name in names)
        assert sorted(names) == sorted(package.namelist())
        package.extractall(tmp_path)

    # No site packages are installed when the entry point first loads.
    subprocess.run(
        [
            sys.executable,
            "-I",
            "-S",
            "-B",
            "-c",
            "import runpy; runpy.run_path('launch.py')",
        ],
        cwd=tmp_path,
        check=True,
        timeout=20,
    )
    # Allow installed dependencies but reject any package loaded from the checkout.
    subprocess.run(
        [
            sys.executable,
            "-I",
            "-B",
            "-c",
            """
import sys
from pathlib import Path
src=Path.cwd()/"src"
sys.path.insert(0,str(src))
import gradient_gym.execution.devices
import gradient_gym.execution.capabilities
import gradient_gym.execution.diagnostics
import gradient_gym.execution.worker
import gradient_gym.execution.providers.huggingface
import gradient_gym.pipeline.remote
for name,module in tuple(sys.modules.items()):
    if name.split(".")[0]=="gradient_gym":
        paths = [module.__file__] if module.__file__ else list(module.__path__)
        assert paths and all(Path(p).resolve().is_relative_to(src) for p in paths), name
""",
        ],
        cwd=tmp_path,
        check=True,
        timeout=30,
    )
