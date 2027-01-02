# Functional programming

Within [style](README.md), this guide applies [expression style: lead to use](expr.md#lead-to-use) to the design of data structures and functions. Writing a program means building a model precise enough to execute on a computer while remaining a clear conceptual model for readers ([meaning theory](../../doc/meaning/theory.md) and [models](../../doc/meaning/models.md)). Functional programming intentionally constrains that computational model to explicit data and explicit transformations—rather than arbitrary procedural scripts or mutable object graphs—so the same structure both runs cleanly on hardware and supports direct local reasoning.

Lead with the data task the program exists to perform: understand the input and output meaning, valid cases, and relationships before choosing representation. The task gives the functions their purpose; the data makes their obligations precise. Composition connects data and functions along the task's path so each result becomes input to the next useful step, while [subtractive design](../../rm/README.md) prunes everything extraneous until only the exact data and computations required remain.

## What is a function?

Sound data and function design depends on five core terms:

- A **program** is executable code that performs a task.

- **Information** is a problem-domain concept of the facts that a task works with, while **data** is the concrete representation of information that code can process in a principled manner.

- Relative to a given layer's boundary, a **computation** transforms explicit **input** data into explicit **output** data without observable interaction outside that contract, while an **effect** reads, mutates, or interacts with state or systems beyond those explicit inputs and outputs. What counts as an effect at a lower layer—such as exclusive local mutation, a storage transaction, or bounded I/O—can be encapsulated inside a [partitioning](part.md) boundary so higher layers see a computation-based API.

- A **function** is a computation unit called with explicit input data to produce explicit output data. Because the transformation it represents defines its meaning, contributors can analyze and manipulate a function using mathematical laws.

- In contrast, a **subroutine** is a procedural unit of code for executing arbitrary instructions, which does not necessarily encode a genuine function (even if a language uses syntax like `fn`).

## Transform data with functions

The default programming habit is code-first development: writing subroutine instructions before understanding the underlying computation. This ad hoc approach results in procedural code without any genuine functions, and it completely skips intentional data design.

Designing clearly correct data and functions reverses that habit, specializing [models: construct a working model](../../doc/meaning/models.md#construct-a-working-model) for executable functional code. Instead of writing instructions as they come to mind, derive the function's structure from the data it transforms so the computational model executes faithfully and stays legible as a conceptual model for readers.

> **Note**
>
> Not every input or execution condition produces a normal output value. When designing a transformation, distinguish between branching outcomes that callers use as normal output data, operational failures declared as explicit errors, and precondition or invariant violations that crash immediately (see [error handling](../quality/err.md)). Both declared errors and invariant crashes are valid, intentional parts of a function's contract when the transformation cannot complete normally.

Follow this six-step recipe to design each function:

1. **Define the computation and the data.** Many tasks are not stated as obvious computations. Identify the exact computation the task requires: what domain information it must consume and what result it must produce. Map that information to explicit data representations, and write examples of valid data. Apply [type: leveraging types across functions and dataflow](../quality/type.md#leveraging-types-across-functions-and-dataflow) so the chosen types exclude invalid domain states before writing runtime checks; if the data cannot represent a necessary distinction, correct the data definition before writing code.

2. **Specify the function.** State the signature—the input and output data types, plus any declared error contract—and write a concise purpose statement defining the transformation and any preconditions that the type system cannot enforce statically (see [type: eliminating unneeded code through types](../quality/type.md#eliminating-unneeded-code-through-types)). Declare the interface with a placeholder body.

3. **Work out examples.** Calculate expected outcomes—outputs, errors, or crashes—for representative inputs before writing the body. Cover typical, boundary, and failure cases to establish expected behaviour independently of the implementation.

4. **Derive the template from the data shape.** Let the shape of the input data dictate the outline of the function body. For example, sum types require branches for each case, compound types require field extraction, and recursive data structures require recursive calls. When input depth is unbounded, enforce an explicit depth bound ([performance: bound work (quantity)](../performance/README.md#bound-work-quantity)) or replace call-stack recursion with an iterative or arena-backed traversal so deep inputs cannot overflow the host stack.

5. **Complete the function.** Fill in the template to transform inputs into outputs, enforce any remaining runtime preconditions, and propagate or raise declared errors, guided by the purpose statement and worked examples.

6. **Test the function.** Verify the worked examples against the implementation, then use [test design: design judgement](../quality/tst/design.md#design-judgement) to select which cases belong in committed tests and at which isolation boundary. When a test fails, trace the defect back to the earlier step: fix the implementation, revise the template, correct the examples, or repair the data definition.

When a task is too large for a single function, divide it into distinct data transformations, design each function with this recipe, and compose them. When the full problem is complex, design the core computation first and add requirements through iterative refinement.

Following this recipe with subtractive design produces data structures and functions that match what the task requires and nothing extra.

## Compose transformations through data and functions

To start composition, take a broad look at the task itself. What is the whole computation? What is all of the data needed for the task?

Use those answers together as the basis for subtractive design, so that the final composition encodes only the structure needed to complete the task, removing any part that does not serve that computation.

Then assemble the data and function composition together along distinct, complementary paths:

- **Compose data structures to build more complex meaning.** Combine values into compound types to represent related facts, or use sum types to represent distinct alternatives, mirroring the domain's governing concepts and relationships. A data structure should never take on extra fields or incidental containers that add no useful meaning to the task.

- **Compose functions to execute more complex computations.** Connect functions into a direct chain that moves the data from its initial inputs to the final result. Do not take unnecessary detours in the dataflow: every function in the chain should advance the computation towards its outcome, without ceremonial wrapper layers or pointless indirection.

Data structures and functions fit together so that every function consumes only the data it needs for its computation, and produces only what the next step expects. A narrow interface is not an attempt at future reuse; it bounds what the function can depend on and keeps each step small enough to verify directly.

The order of composition and dataflow should build a clear story of the program's execution. When data moves directly through explicit transformations, readers can follow the logic from input to result without having to track ambient state or unravel hidden execution paths.

## Avoid shared mutation hazards

Functions are computations with explicit inputs and outputs. Shared mutable state breaks that contract because hidden writes can alter a function's behaviour without appearing in its dataflow.

Separate data access along two axes: **shared versus exclusive (unshared)** and **immutable versus mutable**.

- **Shared and immutable is safe:** Any number of readers—including concurrent cores—can read immutable data without interference.

- **Exclusive (unshared) and mutable is safe:** Mutating data that no other code can observe preserves computational meaning while supporting hardware-sympathetic layouts ([performance: localize work (structure)](../performance/README.md#localize-work-structure) and [performance: parallelize work (execution)](../performance/README.md#parallelize-work-execution)). For example, mutating local state inside a function, transforming an owned value in place, writing into an explicit caller-provided exclusive mutable buffer or arena, or filling disjoint mutable output slices in parallel all preserve a computation's contract.

- **Shared and mutable is the hazard:** When outside code can mutate data that a function reads, or a function mutates data visible to other readers outside its explicit output contract, hidden coupling replaces explicit dataflow.

Shared mutable state is an effect: keep it behind an explicit partition boundary when a subsystem genuinely requires it rather than letting it leak through computation code.

- **Protect functions from external mutation:** Analyze every declared and implicit input so no external write can change a function's observable behaviour while it runs.

- **Keep mutation exclusive and explicit:** Restrict mutation to locally owned values or to exclusive mutable buffers, arenas, or disjoint slices passed explicitly as part of the function's contract.

Use language ownership, immutability, and reference rules where available to enforce exclusive mutation statically (see [type: immutability, ownership, and reference types](../quality/type.md#immutability-ownership-and-reference-types)).

### Building state machines

To manage evolving state without shared mutation, model it as an explicit state machine: a transition function that takes the previous state and an event as input and returns the next state as output.

This structure isolates state changes inside explicit transition functions and protects the rest of the codebase from external mutation. Because each transition is an ordinary computation, the six-step design recipe—including worked examples and boundary-case tests—applies directly.

## Make effects explicit

Most real tasks go beyond single-level computation: they also interact with effects such as external systems, persistent storage, clocks, or shared state.

Design code so that the large majority consists of functions transforming explicit input data into output data, because computations are the most direct code to read, reason about, and verify. Contain the remaining effects behind deliberate layer boundaries so those effects stay visible, narrow, and straightforward to audit.

Functional programming and [partitioning](part.md) reinforce each other directly. Functional computation design gives every partition clean internal transformations, which makes local analysis and refactoring safe. Conversely, partition layering is itself a fundamental tool for functional programming: each partition can encapsulate a lower-level effect—such as exclusive in-place mutation, a database transaction, incremental state, or bounded I/O—and present a simpler computation-based API (or narrower domain effect) to the layer above it.

The pattern known as **functional core, imperative shell** is the simplest two-layer instance of that principle: a thin outer shell owns external I/O and orchestration while delegating core logic to computations underneath. Deeper systems apply the same boundary discipline recursively across as many layers as the domain warrants, keeping outer effects from leaking downward into lower layers ([partitioning: principles](part.md#principles)).

### Interpreting effect programs

To turn effect orchestration into inspectable computation, represent effects as explicit data values that callers compose and pass to an interpreter. Production code runs the composed effect data through a shell interpreter that executes real effects, while targeted unit checks inspect the data directly or run it through a small domain-level interpreter.

When a later effect depends on the outcome of an earlier one, the composed representation typically chains closures for deferred execution—a form of monadic composition executed by a **monadic interpreter**.

Restrict effect-program assembly to a thin orchestration layer so most functions continue working on ordinary domain data rather than effect wrappers. Apply this pattern selectively, because it carries two concrete trade-offs:

- **Runtime overhead:** Chaining closures and boxing deferred effect nodes introduces heap allocation and indirect dispatch, making monadic interpreters unsuitable for tight inner loops or latency-critical hot paths ([performance](../performance/README.md)).

- **Verification blind spots:** A simulated or fake interpreter checks only orchestration logic against its own simplified model; it cannot verify real substrate behaviour such as operating-system, filesystem, subprocess, or storage semantics. Choose between real execution on `tmpfs`, real in-memory engines, and minimal domain-primitive doubles using [test design: design judgement](../quality/tst/design.md#design-judgement).

## Leave OOP goop behind

Reject popular Object-Oriented Programming (OOP) doctrine as toxic "goop" that will corrode good data and function design. The objection is to OOP itself: when code is organized around objects and inheritance, all data becomes obscured behind ceremonies of indirection and attached behaviour.

Encapsulation, the central virtue of OOP, actually conflates two separate design needs: data composition and strong privacy. Data composition groups related facts into larger types, which belongs entirely to functional data design. Strong privacy bounds visibility and protects internal invariants, which belongs entirely to module boundaries.

With functional programming (this guide) handling data composition and [partitioning](part.md) handling strong privacy, what remains of OOP is goop: rigid class hierarchies that do not compose, state trapped inside opaque instances, and artificial noun-objects invented to manage other objects.

Do not confuse a data API with OOP. Methods associated with a data type—such as constructors, inspectors, or functional transformations—are ergonomic syntax for functions operating on that data. They provide readable call chains without adopting OOP's object model or introducing inheritance hierarchies.

Also, language features like traits and dynamic dispatch are not OOP doctrine. Even when the syntax looks object-oriented, they are tools for designing data and functions.

Stick to the data and functions that match exactly what the task requires, and there will be no need for the mutable object graphs that OOP devolves into.
