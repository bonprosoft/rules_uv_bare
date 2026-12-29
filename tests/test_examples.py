"""End-to-end checks against the public targets in examples/."""

import os
import platform
import shutil
import subprocess
import zipfile
from pathlib import Path

import pytest

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
SANDBOX = os.environ.get("EXAMPLE_SANDBOX", "sandboxed")
EXPECTED = {
    "basic": "2 + 3 = 5",
    "native": "msgpack roundtrip: {'result': 5}",
    "env_provider": "pydantic-core validated int: 42",
    "import_from_rules_python": "Hello, world!",
    "native_cross": "msgpack roundtrip: {'result': 5}",
}


def run(cwd, *args):
    return subprocess.run(
        args, cwd=cwd, check=True, text=True, stdout=subprocess.PIPE
    ).stdout.strip()


@pytest.mark.parametrize("name", EXPECTED)
def test_example(name, tmp_path):
    project = EXAMPLES / name
    assert EXPECTED[name] in run(project, "bazel", "run", "//:run")
    # The native example runs its tests against the bundle.
    strategy = [f"--strategy=TestRunner={SANDBOX}"] if name == "native" else []
    run(project, "bazel", "test", "--test_output=errors", *strategy, "//:test")
    assert EXPECTED[name] in run(project, "bazel", "run", "//:run.bundle")
    if name == "basic":
        assert run(project, "bazel", "run", "//:run2") == "10 + 20 = 30"

    out = tmp_path / "deploy"
    run(project, "bazel", "run", "//:deploy", "--", out)
    moved = out.rename(tmp_path / "moved")
    assert EXPECTED[name] in run(tmp_path, moved / "bin/app")
    if name in ("native", "native_cross", "env_provider"):
        # msgpack otherwise silently falls back to pure Python.
        run(tmp_path, moved / "bin/python3", "-I", "-c", "import msgpack._cmsgpack")


def test_cross(tmp_path):
    """Switch targets without cleaning, then run the host bundle again."""
    project = EXAMPLES / "native_cross"
    host = platform.machine()
    targets = ["linux_aarch64", "linux_x86_64"]
    if platform.system() == "Linux":
        targets.remove(f"linux_{host}")

    if requested := os.getenv("CROSS_TARGET"):
        targets = [requested]

    for target in targets:
        out = tmp_path / target
        run(project, "bazel", "run", f"--platforms=//:{target}", "//:deploy", "--", out)
        arch = {
            "linux_x86_64": "x86-64",
            "linux_aarch64": "aarch64",
            "darwin_aarch64": "arm64",
        }[target]
        fmt = "Mach-O" if target.startswith("darwin") else "ELF"
        site = out / "lib/python3.12/site-packages"
        (msgpack,) = (site / "msgpack").glob("_cmsgpack*.so")
        for binary in [out / "bin/python3", msgpack, site / "native_lib/_ext.so"]:
            description = run(tmp_path, "file", "-Lb", binary)
            assert fmt in description and arch in description, (binary, description)
        if artifacts := os.getenv("CROSS_ARTIFACTS"):
            archive = Path(artifacts).resolve() / f"{target}.tar.gz"
            run(out, "tar", "-czf", archive, ".")

    assert EXPECTED["native_cross"] in run(project, "bazel", "run", "//:run.bundle")


@pytest.fixture
def copy_project(tmp_path, request):
    # Keep edits, regenerated locks and Bazel outputs outside the checkout.
    def copy(name):
        project = shutil.copytree(
            EXAMPLES / name,
            tmp_path / name,
            ignore=shutil.ignore_patterns("bazel-*", "user.bazelrc", "__pycache__"),
        )
        module = project / "MODULE.bazel"
        module.write_text(module.read_text().replace('"../.."', f'"{EXAMPLES.parent}"'))
        with (project / ".bazelrc").open("a") as rc:
            rc.write(f'\nstartup --output_base="{tmp_path / "output"}"\n')
        request.addfinalizer(lambda: run(project, "bazel", "shutdown"))
        return project

    return copy


def test_incremental(copy_project, tmp_path):
    project = copy_project("basic")
    (project / "uv.lock").write_text("")
    run(project, "bazel", "run", "//:ws.lock")
    exported = tmp_path / "export"
    run(project, "bazel", "run", "//:ws.export", "--", exported)
    assert run(exported, "uv", "run", "--frozen", "app") == "2 + 3 = 5"

    log = tmp_path / "actions.json"

    def app():
        return run(
            project, "bazel", "run", f"--execution_log_json_file={log}", "//:run.bundle"
        )

    assert app() == "2 + 3 = 5"
    assert "UvBundle" in log.read_text()
    assert app() == "2 + 3 = 5"
    assert "UvBundle" not in log.read_text()
    (project / "lib/lib/__init__.py").write_text("def add(a, b): return a * b\n")
    assert app() == "2 + 3 = 6"
    (project / "app/app/data/config.json").write_text('{"a": 4, "b": 5}')
    assert app() == "4 + 5 = 20"


def test_wheel_override(copy_project):
    project = copy_project("import_from_rules_python")
    patched = shutil.copytree(project / "lib", project / "patched")
    (patched / "lib/__init__.py").write_text('def greet(name): return "patched"\n')
    build = patched / "BUILD.bazel"
    build.write_text(build.read_text().replace('["lib/"]', '["patched/"]'))
    build = project / "BUILD.bazel"
    build.write_text(
        build.read_text().replace(
            "uv_py_workspace(",
            """uv_py_import_wheel(name = "patched", src = "//patched:wheel", dist_name = "Lib")
uv_py_workspace(wheels = [":patched"],""",
        )
    )
    assert "patched" in run(project, "bazel", "run", "//:run.bundle").splitlines()


def test_package_inputs(copy_project):
    project = copy_project("basic")
    (project / "lib/lib/undeclared.json").write_text("{}")
    run(
        project,
        "bazel",
        "build",
        f"--strategy=UvBundle={SANDBOX}",
        f"--strategy=UvBuildWheel={SANDBOX}",
        "//:ws.bundle",
        "//lib:wheel",
    )

    out = project / "bazel-bin"
    (site,) = (out / "ws.bundle_dir/lib").glob("python*/site-packages")
    (wheel,) = (out / "lib/wheel_whl").glob("*.whl")
    with zipfile.ZipFile(wheel) as archive:
        for name in ["lib/__init__.py", "lib/py.typed"]:
            assert archive.read(name) == (site / name).read_bytes()
        assert "lib/undeclared.json" not in archive.namelist()
    assert not (site / "lib/undeclared.json").exists()


def test_distribution_conflicts(copy_project):
    project = copy_project("basic")
    # Bazel validates these declarations before reading the wheel contents.
    wheel = "Demo_Pkg-1.0-py3-none-any.whl"
    (project / wheel).touch()
    (project / "pyproject.toml").touch()
    (project / "BUILD.bazel").write_text(f"""
load("@rules_uv_bare//uv:defs.bzl", "uv_py_import_wheel", "uv_py_package", "uv_py_workspace")

uv_py_import_wheel(name = "first", src = "{wheel}")
uv_py_import_wheel(name = "second", src = "{wheel}", dist_name = "DEMO._-Pkg")
uv_py_package(name = "member", dist_name = "Demo.Pkg")
uv_py_package(name = "app", wheel_deps = [":first", ":second"])

uv_py_workspace(name = "direct", members = [], wheels = [":first", ":second"], lock = "uv.lock", host_python = "3.12")
uv_py_workspace(name = "mixed", members = [":member"], wheels = [":first"], lock = "uv.lock", host_python = "3.12")
uv_py_workspace(name = "indirect", members = [":app"], lock = "uv.lock", host_python = "3.12")
""")
    for workspace, other in [
        ("direct", "second"),
        ("mixed", "member"),
        ("indirect", "second"),
    ]:
        result = subprocess.run(
            ["bazel", "build", "--nobuild", f"//:{workspace}.manifest"],
            cwd=project,
            capture_output=True,
            text=True,
        )
        assert result.returncode != 0, workspace
        for expected in ("demo-pkg", "//:first", f"//:{other}"):
            assert expected in result.stderr, result.stderr


def test_lock_policy(copy_project):
    project = copy_project("import_from_rules_python")
    build = project / "BUILD.bazel"
    lock = project / "uv.lock"
    run(project, "bazel", "run", "//:ws.lock")
    original = lock.read_bytes()

    # Rebuild the wheel without changing its version.
    (project / "lib/lib/__init__.py").write_text('def greet(name): return "updated"\n')
    assert "updated" in run(project, "bazel", "run", "//:run.bundle").splitlines()
    assert lock.read_bytes() == original

    build.write_text(
        build.read_text().replace(
            "uv_py_workspace(", 'uv_py_workspace(lock_policy = "strict",'
        )
    )
    result = subprocess.run(
        ["bazel", "build", "//:ws.bundle"], cwd=project, capture_output=True, text=True
    )
    assert result.returncode != 0, result.stderr
    assert "hash" in result.stderr.lower(), result.stderr
    assert lock.read_bytes() == original

    run(project, "bazel", "run", "//:ws.lock")
    assert run(project, "bazel", "run", "//:run.bundle") == "updated"

    pyproject = project / "app/pyproject.toml"
    # A new direct dependency needs a lock update even if it is already transitive.
    pyproject.write_text(
        pyproject.read_text().replace('["lib"]', '["lib", "iniconfig"]')
    )
    result = subprocess.run(
        ["bazel", "build", "//:ws"], cwd=project, capture_output=True, text=True
    )
    assert result.returncode != 0, result.stderr
    assert "needs to be updated" in result.stderr, result.stderr
