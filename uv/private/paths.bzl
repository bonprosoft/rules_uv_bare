"""Shared path helpers."""

def rlocation_key(short_path, workspace_name):
    """Return the canonical runfiles (rlocation) key for a file's short_path.

    Files in an external repository have a short_path of the form
    ``../<repo>/<path>``, whose rlocation key is ``<repo>/<path>``. For files in
    the main repo the key is ``<workspace_name>/<short_path>``.
    """
    if short_path.startswith("../"):
        return short_path[len("../"):]
    return workspace_name + "/" + short_path

def package_inputs(pkg):
    """Collect declared package inputs, including generated files.

    Args:
        pkg: A UvPyPackageInfo or a member of its transitive_packages list.

    Returns:
        A dict mapping package-relative destinations to exec paths.
    """
    directory, sep, _ = pkg.pyproject.short_path.rpartition("/")
    prefix = directory + sep
    files = {"pyproject.toml": pkg.pyproject.path}
    for f in depset(transitive = [pkg.srcs, pkg.data]).to_list():
        dest = f.short_path.removeprefix(prefix)
        if not f.short_path.startswith(prefix) or dest.startswith("../"):
            fail("%s: %s is outside the directory of %s" % (pkg.label, f.short_path, pkg.pyproject.short_path))
        if dest in files and files[dest] != f.path:
            fail("%s: %s and %s both map to %s" % (pkg.label, files[dest], f.path, dest))
        files[dest] = f.path
    return files
