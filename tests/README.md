# End-to-end tests

Run from the repository root with Bazelisk, uv, a C/C++ compiler, Rust/Cargo
and the usual Unix tools (`file`, `tar`). The examples download dependencies.
The test runner uses a separate uv project so it can run even if the rules break.

```sh
make -C examples                         # full suite
make -C examples basic                   # one example
make -C examples cross                   # switch targets, then run on the host
make -C examples cross-linux_aarch64     # one target
uv run --project tests --locked --python 3.12 pytest -v tests -k incremental
```

The suite runs the dev command, Bazel tests and bundled command for each
example, then moves and runs the deployment. The basic example needs Python
3.12 on PATH because it omits the interpreter. Tests that change files use
temporary copies. The package input test checks that the wheel and bundle
include declared files and exclude an undeclared file.

CI requires `linux-sandbox` or `darwin-sandbox` for the package input builds
and the native example's test runner. On Ubuntu 24.04, CI loads an AppArmor
profile that allows Bazel's `linux-sandbox` binary to create user namespaces.
Locally, Bazel chooses an available sandbox by default. To reproduce the
Linux CI check on a host that allows user namespaces, run
`EXAMPLE_SANDBOX=linux-sandbox make -C examples`.

Builds reuse Bazel and uv caches. `make -C examples clean` clears only the
examples' Bazel outputs. CI starts with fresh runners. Set `CROSS_ARTIFACTS`
to an existing directory to keep the Linux deployment archives.

[CI](../.github/workflows/examples.yml) runs the suite on Linux x86_64 and
macOS arm64. Both build for Linux aarch64, and macOS also builds for Linux
x86_64. Each archive runs on a matching Linux runner without a source checkout.
