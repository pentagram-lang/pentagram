# Pentagram

Pentagram is a programming language being built around a single premise: coding is reasoning. Instead of trading **ergonomics**, **determinism**, and **efficiency** against one another, Pentagram treats them as one problem—pairing immutable values, explicit effects and errors, and postfix dataflow with copy-on-write value semantics and structured concurrency to benefit both humans and machines.

Today, the language design is aspirational and the implementation is early: `boot/` holds an initial Rust bootstrap pipeline and shell, and `core/` holds the first `.penta` files.

## Manifesto

The [Pentagram manifesto](manifesto.md) states the principles and motivation behind the language. It records aspirational design rather than current repository behaviour.

## Language tour

The [language tour](tour/README.md) presents Pentagram's intended syntax, type system, error handling, and module model in code. Like the manifesto, it records aspirational design under review and serves as the reference for writing or analyzing Pentagram programs.

## Contributing

The [contribution guide](CONTRIBUTING.md) sets the shared baseline for every change: how the manifesto's aims apply and what makes work clearly correct, governing both authoring and review.

## Setup

The [setup guide](setup.md) covers installing the repository's Nix profile, running repository commands, and initializing a colocated Jujutsu checkout.

## Bootstrap

The [bootstrap workspace](boot/README.md) (`boot/`) holds Pentagram's early Rust implementation, from lexing and parsing through evaluation, incremental state, and the interactive shell (`0 run`, `0 check btest`).

## Core

The [core library](core/README.md) (`core/`) holds Pentagram's initial `.penta` programs and language tests, run through the bootstrap shell with `0 check test`.

## Subtractive design

[Subtractive design](rm/README.md) is the primary design tool across code and documentation, keeping the repository limited to what the current system requires by removing unused or outdated material and avoiding speculative future support.

## Documentation standards

Documentation is part of Pentagram's working system rather than an afterthought around code. The [documentation standards](doc/README.md) govern how repository surfaces carry meaning, organize topology, express house style and terminology, and establish documentation quality.

## Coding standards

The [coding standards](code/README.md) govern implementation and implementation tests across performance, functional and partitioned style, strong typing, error handling, lint, testing, and code review. They define repository-wide engineering standards rather than a bootstrap compiler design document.

## Environment engineering

Accurate documentation and working code can still mislead participants when they interact poorly. [Environment engineering](env/README.md) studies and designs how documentation and code together shape what humans and agents understand, do, and observe.

## Project workflow

Meaningful work runs through the [project workflow](proj/README.md): durable charters, stages, typed tasks, goals, decisions, blockers, evidence, `.tmp/<project-name>/` working directories, and `0 proj ref` file references stored outside published history.

## Command plane

The [command plane](zero/README.md) documents the `0` CLI (`zero/`) for formatting, validation checks, test suites, Watchman-driven incremental checks, the boot shell, and preflighted agent launches.

## Agent system

The [Pentagram agent system](sys.md) defines the operating contract, context-loading rules, tool rules, and authority boundaries for LLM agents working in the repository. Its requirements govern agents rather than humans.

## Buildkite CI

[Buildkite CI](.buildkite/README.md) documents the pull-request merge-gate pipeline (`0 check`), its Nix build cache, and how to inspect remote build state with `bk`.

## Source control

The [source-control guide](source-control.md) documents Pentagram's colocated Jujutsu repository model, mutable-change workflow, operation recovery, and branch-publication sequence over a Git backend.

## Licence

The [licence](LICENSE.md) states the MIT License terms for using, copying, and modifying the repository.
