# Pentagram

Pentagram is a programming language being built around a single premise: coding is reasoning. Instead of trading **ergonomics**, **determinism**, and **efficiency** against one another, Pentagram treats them as one problem—pairing immutable values, explicit effects and errors, and postfix dataflow with copy-on-write value semantics and structured concurrency to benefit both humans and machines.

Today, the language design is aspirational and the implementation is early: `boot/` holds an initial Rust bootstrap pipeline and shell, and `core/` holds the first `.penta` files.

Pentagram's documentation and code are dual-licensed under the [Apache License, Version 2.0](LICENSE-APACHE) and the [MIT License](LICENSE-MIT) (`MIT OR Apache-2.0`), permitting use, copying, and modification under either licence.

## Manifesto

The [Pentagram manifesto](manifesto.md) defines the principles and aims motivating the language, recording aspirational design rather than current repository behaviour. It is the basis for judging whether a proposed design fits Pentagram's direction.

## Language tour

The [language tour](tour/README.md) illustrates Pentagram's intended language design in code. Like the manifesto, it describes aspirational design under review and serves as the starting point before writing or analyzing `.penta` programs.

## Contributing

The [contribution guide](CONTRIBUTING.md) sets the acceptance baseline for every change, grounding clear correctness in the manifesto's aims and subordinating code to its governing documentation. It applies whenever proposing, implementing, or reviewing repository work.

## Setup

The [setup guide](setup.md) covers configuring a new checkout or upgrading Nix and Devenv: installing Nix and Devenv, activating the Devenv shell, initializing Jujutsu, and introducing the separate workflow tools.

## Bootstrap

The [bootstrap workspace](boot/README.md) (`boot/`) implements Pentagram's early Rust pipeline and interactive shell, runnable with `0 run` and tested via `0 check btest`. It is the starting point for changing or inspecting the current compiler stages, incremental state, or shell runtime.

## Core

The [core library](core/README.md) (`core/`) implements Pentagram's initial `.penta` programs and language tests (`*.test.penta`), exercised through the bootstrap shell with `0 check test` and watched via `0 watch`—the place to inspect or extend core language behaviour and `.penta` test cases.

## Build system

The [build system](buck/README.md) (`buck/`) configures Buck2 toolchains, `debug`/`release` modes, first-party Rust rules, BXL entrypoints, and `rust-analyzer` discovery—the surface for changing build rules, modes, toolchains, or editor integration.

## Vendored dependencies

[Vendored dependencies](vendor/README.md) (`vendor/`) holds upstream Git snapshots of `boot/`'s third-party Rust crates for offline Buck2 builds, validated with `0 check vendor`; it is the reference when adding, updating, or auditing vendored crates.

## Subtractive design

[Subtractive design](rm/README.md) keeps the repository limited to what the current system requires, removing unused material rather than preserving speculative support. It applies whenever a change adds, reshapes, or repairs code, documentation, or supporting configuration.

## Documentation standards

Documentation serves as the repository's living map and primary semantic authority; the [documentation standards](doc/README.md) define how local surfaces carry descriptive meaning, organize exploratory reading paths, express prose consistently, and prove their quality—governing any work that writes, reorganizes, or judges documentation.

## Coding standards

Code executes faithfully, including its defects, and unclear construction compounds with every subsequent edit. The [coding standards](code/README.md) govern how written code expresses documented meaning clearly for both readers and machines, combining speed, verifiable structure, and practical assurance against defects whenever writing, refactoring, or judging code.

## Environment standards

Accurate documentation and working code can still fight the humans and agents using them when their interaction hides state, wastes attention, or steers action poorly. The [environment standards](env/README.md) govern how documentation and code work together to leverage human and agent capabilities across workflows, diagnostics, and operating surfaces.

## Independent review

Authoring context can hide defects that a fresh reader spots immediately. [Independent review](review/README.md) establishes the protocol for unsteered inspections and report triage across documentation, code, and environment quality whenever a change warrants independent verification.

## Project system

Meaningful work runs through the [project system](proj/README.md), where each project acts as a durable, external memory and self-constructed workflow guide for its remaining work under `.tmp/`. Starting work, settling decisions, and resuming after an interruption all go through `0 proj`.

## Command plane

The [command plane](zero/README.md) unifies repository automation under the `0` CLI (`zero/`), spanning formatting, validation, tests, watch mode, the bootstrap shell, and preflighted agent launches. It is the guide for running local checks, configuring continuous feedback, or modifying `zero/` internals.

## Agent system

The [Pentagram agent system](sys.md) sets the operating contract for LLM agents working in the repository, binding them to repository authority, context recovery, tool rules, and handoff expectations. Its requirements govern agents rather than humans, and it is the reference when maintaining agent behaviour.

## Buildkite CI

[Buildkite CI](.buildkite/README.md) defines the repository-side pull-request merge gate (`0 check`), its Nix cache volume setup, and remote build inspection with `bk`. It is the reference when diagnosing CI failures, checking pull-request status, or adjusting the pipeline configuration.

## Source control

The [source-control guide](source-control.md) defines Pentagram's colocated Jujutsu workflow over a Git backend, keeping working-copy snapshots, exported Git state, and published branches predictable across everyday changes, mistake recovery, and branch publication.
