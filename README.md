# Pentagram

Pentagram is a programming language being built around a single premise: coding is reasoning. Instead of trading **ergonomics**, **determinism**, and **efficiency** against one another, Pentagram treats them as one problem—pairing immutable values, explicit effects and errors, and postfix dataflow with copy-on-write value semantics and structured concurrency to benefit both humans and machines.

Today, the language design is aspirational and the implementation is early: `boot/` holds an initial Rust bootstrap pipeline and shell, and `core/` holds the first `.penta` files.

Pentagram's documentation and code are dual-licensed under the [Apache License, Version 2.0](LICENSE-APACHE) and the [MIT License](LICENSE-MIT) (`MIT OR Apache-2.0`), permitting use, copying, and modification under either licence.

## Manifesto

The [Pentagram manifesto](manifesto.md) states the principles and motivation behind the language. It records aspirational design rather than current repository behaviour.

## Language tour

The [language tour](tour/README.md) presents Pentagram's intended syntax, type system, error handling, and module model in code. Like the manifesto, it records aspirational design under review and serves as the reference for writing or analyzing Pentagram programs.

## Contributing

The [contribution guide](CONTRIBUTING.md) sets the shared baseline for every change: how the manifesto's aims apply, what makes work clearly correct, and why code is acceptable only as a clearly correct expression of clearly correct governing documentation.

## Setup

The [setup guide](setup.md) covers installing the repository's Nix profile, running repository commands, and initializing a colocated Jujutsu checkout.

## Bootstrap

The [bootstrap workspace](boot/README.md) (`boot/`) holds Pentagram's early Rust implementation, from lexing and parsing through evaluation, incremental state, and the interactive shell (`0 run`, `0 check btest`).

## Core

The [core library](core/README.md) (`core/`) holds Pentagram's initial `.penta` programs and language tests, run through the bootstrap shell with `0 check test`.

## Subtractive design

[Subtractive design](rm/README.md) is the primary design tool across code and documentation, keeping the repository limited to what the current system requires by removing unused or outdated material and avoiding speculative future support.

## Documentation standards

Documentation is the primary semantic authority and working index for Pentagram's systems. The [documentation standards](doc/README.md) govern how local documentation surfaces carry meaning, organize topology, express house style and terminology, and establish quality.

## Coding standards

Code is Pentagram's executable interface to the machine, where defects run faithfully and unclear construction compounds over time for future contributors. The [coding standards](code/README.md) define how code expresses its governing documentation with speed, structural clarity, and practical assurance against defects.

## Environment engineering

Accurate documentation and working code can still mislead participants when they interact poorly. [Environment engineering](env/README.md) studies and designs how documentation and code together shape what humans and agents understand, do, and observe.

## Independent review

Authoring context can hide defects that a fresh reader spots immediately. [Independent review](review/README.md) defines the shared protocol for unsteered inspections and the workflow for evaluating their reports across documentation, code, and environment quality.

## Project workflow

Meaningful work runs through the [project workflow](proj/README.md): durable stages, tasks, goals, and logs used for managing project-based work.

## Command plane

The [command plane](zero/README.md) documents the `0` CLI (`zero/`) for formatting, validation checks, test suites, Watchman-driven incremental checks, the boot shell, and preflighted agent launches.

## Agent system

The [Pentagram agent system](sys.md) defines the operating contract, context-loading rules, tool rules, and authority boundaries for LLM agents working in the repository. Its requirements govern agents rather than humans.

## Buildkite CI

[Buildkite CI](.buildkite/README.md) documents the pull-request merge-gate pipeline (`0 check`), its Nix build cache, and how to inspect remote build state with `bk`.

## Source control

The [source-control guide](source-control.md) documents Pentagram's colocated Jujutsu repository model, mutable-change workflow, operation recovery, and branch-publication sequence over a Git backend.
