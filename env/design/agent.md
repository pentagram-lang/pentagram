# Agent design

Within [environment design](README.md), agent design applies [shared design](shared.md) to the mechanisms specific to agent encounters. When environmental text reaches model context, [theory: LLM probability conditioning](../theory.md#llm-probability-conditioning) makes that text a direct input to token generation, while actual execution through tools and systems determines what generated choices permit or produce and supplies the observations that condition later steps.

Start from shared design first. Agents perform best when they work as less-constrained reasoners on rich, shared human-and-agent descriptive surfaces rather than inside narrow agent-only rule piles. Apply the principles below only where autoregressive generation, finite context windows, and execution inside a **harness** (the program running the agent) introduce genuinely distinct considerations.

## Treat context as an interface, not a dump

Every token in an agent's active context conditions what the model generates next, whether or not that token is relevant ([theory: LLM probability conditioning](../theory.md#llm-probability-conditioning)). More context is therefore not automatically more understanding: irrelevant material dilutes salient cues, competing rules condition contradictory behaviour, and excess text consumes a finite window and brings **compaction** sooner. During compaction, the harness replaces earlier conversation history with a shorter **compaction statement**.

Keep **required reading**—such as entry surfaces, curated task reading, and runtime tool output—intentional, concise, and primarily descriptive ([description and guidance](../../doc/meaning/guidance.md)), letting the agent explore deeper local documentation on demand. Keep the role of adjacent content unmistakable through clear structural separation so governing boundaries, task inputs, and untrusted or external outputs cannot blend together. Apply [shared design: reinforce one conceptual model through consistency and repetition](shared.md#reinforce-one-conceptual-model-through-consistency-and-repetition) so priming cues, consistent terminology, and canonical links strengthen key concepts across context positions without adding low-value bulk or competing paraphrases.

> **Example**
>
> A governing publication contract lives in one canonical document while an active task owns only the target identifier and an immediate safety boundary. Giving the agent the target, that local boundary, and a link to the contract keeps required reading lean, whereas dumping the full contract or a drifting paraphrase into every prompt wastes context and risks conflicting with the governing text.

## Recover the frame after mid-encounter compaction

Compaction replaces earlier conversation history with a compaction statement that stands in for the discarded context. That statement is meant to help the agent continue from where work left off, yet what it preserves is determined by the harness, and an agent cannot tell from the statement alone what was omitted or paraphrased.

Design the environment so continuing does not depend on a lossless compaction statement. Keep governing contracts, settled decisions, and active work state in durable surfaces that an agent can reload, and provide a clear recovery path before work resumes.

## Make tool interfaces and output concise and exact

To an agent, a tool is any executable interface it can pick up and invoke—for example, a CLI command, local script, web API, MCP server, or harness-exposed function call. Agents invoke tools from whatever interface text enters context (such as help text, command grammars, or structured schemas) rather than exploring visually, and every response a tool emits enters context directly as required reading. An ambiguous name, noisy success output, or a speculative fix prescription distorts subsequent token generation just as directly as a flawed entry document.

Express exact inputs, side effects, and failure or authorization boundaries directly in the tool interface and outputs. Distinguish refusal, no-op, partial execution, and completion explicitly across exit status, text output, or return payloads, and state failures through clear problem descriptions (with diagnostic guidance only when warranted) rather than fix scripts that an agent may follow blindly under wrong preconditions.

> **Example**
>
> A publication command or API takes an explicit target and reports whether it changed a remote system; when authorization is missing, it refuses without side effects and names the missing condition. A generic wrapper with silent exit codes hides both the boundary and the resulting state.

## Do not patch bad runs with ad hoc instructions

After a bad agent run, the instinctive reaction is to bolt a special-case rule onto a high-leverage surface—such as a system prompt or root guide—to stop that failure from recurring. Worse, that patch often passes an immediate re-test.

That shortcut fights the agent's capability instead of strengthening the environment. A patch tuned to one failure conditions every encounter where its surface loads, accumulates conflicting guidance, may not generalize across models or harnesses, and adds noise that humans reading the same surface must read past. Trace the underlying cause through [intent](../intent.md), [shared design](shared.md), and [environment criteria](../quality/criteria.md), and repair or simplify the enabling surface under [subtractive design](../../rm/README.md) instead of accreting special-case rules.

## Record agent assumptions for the design process

For the environment design process, document the agent-specific mechanisms the design relies on—how context reaches the model, how the agent recovers after compaction, and how it invokes tools—within [shared design: produce a unified design hypothesis](shared.md#produce-a-unified-design-hypothesis). Mark any assumptions about the model or external harness explicitly, because behaviour observed on one model or harness does not automatically generalize to others.

Examine the same proposed environment through [human design](human.md) as well, because an agent benefit never excuses an important undesirable environmental effect on humans ([shared design: prevent cross-participant compensation](shared.md#prevent-cross-participant-compensation)).
