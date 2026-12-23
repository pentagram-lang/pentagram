# Bootstrap

`boot/` contains Pentagram's early Rust bootstrap packages (`boot/*/BUCK`, listed in [`workspace.bzl`](../workspace.bzl)), covering lexing, parsing, resolution, analysis, evaluation, incremental state, test execution, and the interactive shell (`boot_shell`).

Run the bootstrap shell with `0 run`, and run the Rust unit test suite with `0 check btest` (see the [command plane](../zero/README.md)). Detailed bootstrap implementation documentation is intentionally deferred while the language design and contributor environment remain in early development.
