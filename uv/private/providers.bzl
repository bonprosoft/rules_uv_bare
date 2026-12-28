"""Providers for rules_uv_bare."""

def normalize_dist_name(name):
    """Return the normalized Python distribution name used by both providers."""
    parts = name.lower().replace("_", "-").replace(".", "-").split("-")
    return "-".join([part for part in parts if part])

UvPyPackageInfo = provider(
    "Package info",
    fields = {
        "label": "Stringified Bazel label",
        "dist_name": "Python distribution name (PyPI/dist name)",
        "pyproject": "The pyproject.toml File",
        "srcs": "Depset of source files",
        "data": "Depset of data files",
        "transitive_packages": "List of structs(**UvPyPackageInfo) including self",
        "transitive_wheels": "List of structs(**UvPyWheelInfo) including self",
    },
)

UvPyWheelInfo = provider(
    "Wheel info",
    fields = {
        "label": "Stringified Bazel label",
        "wheel": ".whl File",
        "dist_name": "Python distribution name (PyPI/dist name)",
        "frozen": "If False, the wheel hash is re-resolved into uv.lock each build",
    },
)

UvBuildEnvInfo = provider(
    "Environment variables and toolchain files to forward to uv sync and wheel builds.",
    fields = {
        "env": "Dict of environment variable name to value",
        "files": "Depset of files required by the environment (e.g. CC toolchain sysroot, runtime libs)",
    },
)

UvPyManifestInfo = provider(
    "uv workspace manifest Info (for internal use only)",
    fields = {
        "manifest_file": "JSON file for manifest",
        "lock_file": "uv.lock File",
        "wheel_inputs": "List of wheel File objects",
        "pyproject_inputs": "List of pyproject.toml File objects",
        "src_files": "Depset of source files",
        "data_files": "Depset of data files",
        "packages": "Resolved workspace packages with their declared inputs",
        "member_files": "Depset of all package files (pyproject + srcs + data) for direct and transitive members",
        "host_python": "uv python key for the host interpreter",
    },
)

UvPyWorkspaceInfo = provider(
    "Environment produced by uv_py_workspace or its .bundle target.",
    fields = {
        "directory": "Directory artifact containing .venv for development or bin for a bundle.",
        "marker": "File containing the absolute development workspace path, or None for a bundle.",
    },
)
