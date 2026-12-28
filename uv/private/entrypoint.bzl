"""uv_py_entrypoint and uv_py_test rules."""

load("//uv/private:paths.bzl", "rlocation_key")
load("//uv/private:providers.bzl", "UvPyWorkspaceInfo")

def _shell_double_quote(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("`", "\\`") + '"'

def _uv_py_venv_impl(ctx):
    workspace = ctx.attr.workspace[UvPyWorkspaceInfo]

    # Wrap each element with double-quote so $(rlocation ...) will be expanded.
    cmd_str = " ".join([_shell_double_quote(c) for c in ctx.attr.cmd])

    if workspace.marker == None:
        rlocation_path = rlocation_key(workspace.directory.short_path, ctx.workspace_name)
        venv_bin_expr = '"$(rlocation "{}")/bin"'.format(rlocation_path)
    else:
        rlocation_path = rlocation_key(workspace.marker.short_path, ctx.workspace_name)
        venv_bin_expr = '"$(head -1 "$(rlocation "{}")")/.venv/bin"'.format(rlocation_path)

    script = ctx.actions.declare_file(ctx.attr.name)
    ctx.actions.expand_template(
        template = ctx.file._script_template,
        output = script,
        substitutions = {
            "@@VENV_BIN@@": venv_bin_expr,
            "@@CMD@@": cmd_str,
        },
        is_executable = True,
    )

    # Data targets contribute both their outputs and their own runfiles.
    data_files = depset(transitive = [d[DefaultInfo].files for d in ctx.attr.data])
    deps = [ctx.attr.workspace, ctx.attr._runfiles_lib] + ctx.attr.data
    runfiles = ctx.runfiles(transitive_files = data_files).merge_all([
        dep[DefaultInfo].default_runfiles
        for dep in deps
    ])

    return [DefaultInfo(executable = script, runfiles = runfiles)]

_COMMON_ATTRS = {
    "workspace": attr.label(mandatory = True, providers = [UvPyWorkspaceInfo]),
    "cmd": attr.string_list(mandatory = True),
    "data": attr.label_list(default = [], allow_files = True),
    "_script_template": attr.label(
        default = Label("@rules_uv_bare//uv/private:venv_entrypoint.sh.tpl"),
        allow_single_file = True,
    ),
    "_runfiles_lib": attr.label(
        default = "@rules_shell//shell/runfiles",
    ),
}

_uv_py_entrypoint_rule = rule(
    implementation = _uv_py_venv_impl,
    executable = True,
    attrs = _COMMON_ATTRS,
)

def _uv_py_test_impl(ctx):
    # Editable workspaces reference paths outside the test runfiles.
    workspace = ctx.attr.workspace[UvPyWorkspaceInfo]
    requirements = {"no-remote": "1"} if workspace.marker == None else {"local": "1"}
    return _uv_py_venv_impl(ctx) + [testing.ExecutionInfo(requirements = requirements)]

_uv_py_entrypoint_test = rule(
    implementation = _uv_py_test_impl,
    test = True,
    attrs = _COMMON_ATTRS,
)

def uv_py_entrypoint(name, workspace, cmd, **kwargs):
    """Runs a command in the workspace venv.

    Also creates a ``<name>.bundle`` sub-target that uses the relocatable self-contained env.

    ``cmd`` is embedded in the built binary, so both ``bazel run``
    and direct invocation (``./bazel-bin/<name>``) work.

    ``rlocation`` bash function is supported in ``cmd`` to reference data files.

    ```bzl
    # Creates :run (dev) and :run.bundle (self-contained, bundle)
    uv_py_entrypoint(
        name = "run",
        workspace = ":ws",
        cmd = ["my-app"],
    )
    ```

    Args:
        name: target name.
        workspace: uv_py_workspace target.
        cmd: command as a list of strings (e.g. ``["my-app"]`` or
            ``["python", "script.py"]``). Supports ``$(rlocation REPO/path)``
            for referencing runfiles.
        **kwargs: additional arguments forwarded to the underlying rule.
    """
    _uv_py_entrypoint_rule(name = name, workspace = workspace, cmd = cmd, **kwargs)
    bundle_kwargs = dict(kwargs)
    bundle_kwargs["tags"] = ["manual"] + bundle_kwargs.get("tags", [])
    _uv_py_entrypoint_rule(name = name + ".bundle", workspace = workspace + ".bundle", cmd = cmd, **bundle_kwargs)

def uv_py_test(name, workspace, cmd, **kwargs):
    """Runs a command in the workspace venv as a test.

    Tests using an editable workspace run locally without sandboxing.
    Use the workspace's ``.bundle`` target to allow local sandboxing.
    See ``uv_py_entrypoint`` for details on ``cmd`` and ``rlocation`` support.

    ```bzl
    uv_py_test(
        name = "test",
        workspace = ":ws",
        cmd = ["pytest", "tests/"],
    )
    ```

    Args:
        name: target name.
        workspace: uv_py_workspace target or its ``.bundle`` target. For bundles,
            include any test sources needed at runtime in ``data``.
        cmd: command as a list of strings (e.g. ``["pytest", "tests/"]``).
            Supports ``$(rlocation REPO/path)`` for referencing runfiles.
        **kwargs: additional arguments forwarded to the underlying rule.
    """
    _uv_py_entrypoint_test(name = name, workspace = workspace, cmd = cmd, **kwargs)
