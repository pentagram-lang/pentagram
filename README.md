# Pentagram

Pentagram is a programming language being built around a single premise: coding is reasoning. Instead of trading **ergonomics**, **determinism**, and **efficiency** against one another, Pentagram treats them as one problem—pairing immutable values, explicit effects and errors, and postfix dataflow with copy-on-write value semantics and structured concurrency to benefit both humans and machines.

Today, the language design is aspirational and the implementation is early: `boot/` holds an initial Rust bootstrap pipeline and shell, and `core/` holds the first `.penta` files.

Pentagram's documentation and code are dual-licensed under the [Apache License, Version 2.0](LICENSE-APACHE) and the [MIT License](LICENSE-MIT) (`MIT OR Apache-2.0`), permitting use, copying, and modification under either licence.

## Manifesto

The [Pentagram manifesto](manifesto.md) defines the principles and aims motivating the language, recording aspirational design rather than current repository behaviour. Readers turn to it when evaluating whether a proposed design aligns with Pentagram's direction.

## Language tour

The [language tour](tour/README.md) illustrates Pentagram's intended language design in code. Like the manifesto, it describes aspirational design under review, and readers consult it before writing or analyzing `.penta` programs.

## Contributing

The [contribution guide](CONTRIBUTING.md) sets the acceptance baseline for every change, grounding clear correctness in the manifesto's aims and subordinating code to its governing documentation. Contributors use it whenever proposing, implementing, or reviewing repository work.

## Setup

The [setup guide](setup.md) walks through installing Nix and Devenv, activating the checkout's Devenv shell with `devenv hook` and `devenv allow` (or running commands through `devenv shell --`), and initializing a colocated Jujutsu checkout. It also introduces the workflow CLIs outside Devenv (`jj`, `rg`, `gh`, and agent provider CLIs), making it the entry point for configuring a new checkout or upgrading Nix or Devenv.

## Bootstrap

The [bootstrap workspace](boot/README.md) (`boot/`) implements Pentagram's early Rust pipeline and interactive shell, runnable with `0 run` and tested via `0 check btest`. It is the starting point for changing or inspecting the current compiler stages, incremental state, or shell runtime.

## Core

The [core library](core/README.md) (`core/`) collects Pentagram's initial `.penta` programs and language tests (`*.test.penta`), exercised through the bootstrap shell with `0 check test` and watched via `0 watch`. Contributors turn there when working on core language behaviour or authoring `.penta` test cases.

## Build system

The [build system](buck/README.md) (`buck/`) configures Buck2 toolchains, `debug`/`release` modes, first-party Rust rules, BXL entrypoints, and `rust-analyzer` discovery. Contributors consult it when changing build rules, modes, toolchains, or editor integration.

## Vendored dependencies

[Vendored dependencies](vendor/README.md) (`vendor/`) holds upstream Git snapshots of `boot/`'s third-party Rust crates for offline Buck2 builds, validated with `0 check vendor`.

## Subtractive design

[Subtractive design](rm/README.md) governs how contributors keep the repository limited to what the current system requires, removing unused material rather than preserving speculative support. It applies whenever a change adds, reshapes, or repairs code, documentation, or supporting configuration.

## Documentation standards

Because documentation serves as the primary semantic authority for Pentagram's systems, the [documentation standards](doc/README.md) define how local surfaces carry meaning, organize their reading paths, express prose consistently, and prove their quality. Authors consult this hierarchy when creating, reorganizing, or validating documentation.

## Coding standards

Code executes faithfully, including its defects, and unclear construction compounds with every subsequent edit. The [coding standards](code/README.md) govern how implementation realizes its documentation with clarity, speed, and practical assurance against defects, guiding contributors who write, structure, or verify code.

## Environment standards

Accurate documentation and working code can still mislead participants when they interact poorly. The [environment standards](env/README.md) govern how documentation and code work together to shape what humans and agents understand, do, and observe, serving changes that affect workflows, diagnostics, or operating surfaces.

## Independent review

Authoring context can hide defects that a fresh reader spots immediately. [Independent review](review/README.md) establishes the protocol for unsteered inspections and report triage, supporting contributors who request, run, or evaluate reviews across documentation, code, and environment quality.

## Project system

Meaningful work runs through the [project system](proj/README.md), which tracks charters, stages, tasks, goals, and handoff state under `.tmp/` via `0 proj`. Contributors rely on it to start, bound, resume, and verify multi-step work across sessions.

## Command plane

The [command plane](zero/README.md) unifies repository automation under the `0` CLI (`zero/`), spanning formatting, validation, tests, watch mode, the bootstrap shell, and preflighted agent launches. It is the guide for running local checks, configuring continuous feedback, or modifying `zero/` internals.

## Agent system

The [Pentagram agent system](sys.md) sets the operating contract for LLM agents working in the repository, binding them to repository authority, context recovery, tool rules, and handoff expectations. Its requirements govern agents rather than humans; human contributors consult it when maintaining agent behaviour.

## Buildkite CI

[Buildkite CI](.buildkite/README.md) defines the repository-side pull-request merge gate (`0 check`), its Nix cache volume setup, and remote build inspection with `bk`. It is the reference when diagnosing CI failures, checking pull-request status, or adjusting the pipeline configuration.

## Source control

The [source-control guide](source-control.md) defines Pentagram's colocated Jujutsu workflow over a Git backend, keeping working-copy snapshots, exported Git state, and published branches predictable. Contributors follow it whenever managing changes, recovering from mistakes, or preparing a branch for publication.
