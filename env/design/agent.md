# Agent design

Within [environment design](README.md), agent design applies [shared design](shared.md) to the mechanisms specific to agent encounters. When environmental text reaches model context, [theory: LLM probability conditioning](../theory.md#llm-probability-conditioning) makes that text a direct input to token generation, while actual execution through tools and systems determines what generated choices permit or produce and supplies the observations that condition later steps.

Start from shared design first; most improvements to an environment's structure and execution benefit agents and humans together. Apply the principles below where autoregressive generation, finite context windows, and execution inside a **harness** (the program running the agent) create agent-specific constraints.

## Treat context as an interface, not a dump

Every token in an agent's active context conditions what the model generates next, whether or not that token is relevant ([theory: LLM probability conditioning](../theory.md#llm-probability-conditioning)). More context is therefore not automatically more understanding: irrelevant material dilutes salient cues, competing copies of a rule condition contradictory behaviour, and excess text consumes a finite window and brings **compaction** sooner. During compaction, the harness replaces earlier conversation history with a shorter **compaction statement**.

Include information in context only when the agent needs it to understand the task or act correctly. Keep the role of adjacent content unmistakable through clear structural separation so governing instructions, task inputs, and untrusted or external outputs cannot blend together. Apply [shared design: reinforce one conceptual model through consistency and repetition](shared.md#reinforce-one-conceptual-model-through-consistency-and-repetition) so priming cues, consistent terminology, and canonical links strengthen key rules across context positions without adding low-value bulk or competing paraphrases.

> **Example**
>
> A governing publication policy lives in one canonical document while an active task owns only the target identifier and an immediate safety rule. Giving the agent the target, that local boundary, and a link to the policy keeps context lean, whereas dumping the full policy or a drifting paraphrase into every prompt wastes context and risks conflicting with the governing rule.

## Recover the frame after mid-encounter compaction

Compaction replaces earlier conversation history with a compaction statement that stands in for the discarded context. That statement is meant to help the agent continue from where work left off, yet what it preserves is determined by the harness, and an agent cannot tell from the statement alone what was omitted or paraphrased.

Design the environment so continuing does not depend on a lossless compaction statement. Keep governing instructions, settled decisions, and current work state in durable surfaces that an agent can reload, and provide a clear recovery path before work resumes.

## Make tool interfaces precise for autoregressive selection

To an agent, a tool is any executable interface it can pick up and invoke—for example, a CLI command, local script, web API, MCP server, or harness-exposed function call. Agents invoke tools by generating calls from whatever interface text enters context (help output, command grammars, API contracts, or structured schemas) rather than exploring visually. An ambiguous name, an overloaded action, or an opaque response leaves the system's actual semantics out of context, forcing the model to fill the gap from prior training.

Express exact inputs, side effects, authorization boundaries, and failure conditions directly in the tool interface the agent reads and in the outputs it receives. Distinguish refusal, no-op, partial execution, and completion explicitly across exit status, text output, or return payloads so subsequent token generation conditions on the state that actually resulted.

> **Example**
>
> A publication command or API takes an explicit target and reports whether it changed a remote system; when authorization is missing, it refuses without side effects and names the missing condition. A generic wrapper with silent exit codes hides both the boundary and the resulting state.

## Do not patch bad runs with ad hoc instructions

After a bad LLM run, the instinctive reaction is to bolt a highly specific block of text onto the highest-leverage surface—such as a system prompt or root guide—to stop that failure from happening again. Worse, that patch may even pass an immediate re-test.

That shortcut bypasses the environment design process. A patch tuned to one failure conditions behaviour everywhere its surface loads, including in tasks that never had the problem, may not generalize across models or harnesses, and adds noise that humans reading the same surface must read past. A reactive patch also violates [subtractive design](../../rm/README.md), which sound environment design serves by tracing the underlying cause through [intent](../intent.md), [shared design](shared.md), and [environment criteria](../quality/criteria.md) instead of accreting special-case rules.

## Record agent assumptions for the design process

For the environment design process, document the agent-specific mechanisms the design relies on—how context reaches the model, how the agent recovers after compaction, and how it invokes tools—within [shared design: produce a unified design hypothesis](shared.md#produce-a-unified-design-hypothesis). Mark any assumptions about the model or external harness explicitly, because behaviour observed on one model or harness does not automatically generalize to others.

Examine the same proposed environment through [human design](human.md) as well, because an agent benefit never excuses an important undesirable environmental effect on humans ([shared design: prevent cross-participant compensation](shared.md#prevent-cross-participant-compensation)).
