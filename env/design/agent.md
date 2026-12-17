# Agent design

Within [environment design](README.md), agent design applies [shared design](shared.md) to the mechanisms specific to agent encounters. When environmental text reaches model context, [theory: LLM probability conditioning](../theory.md#llm-probability-conditioning) makes that text a direct input to token generation, while actual execution through tools and systems determines what generated choices permit or produce and supplies the observations that condition later steps.

Start from shared design first; most improvements to an environment's structure and execution benefit agents and humans together. Apply the principles below where autoregressive generation, finite context windows, and harnessed execution create agent-specific constraints.

## Treat context as an interface, not a dump

Every token serialized into an agent's active context can shift the next generated token. More context is not automatically more understanding: irrelevant material dilutes salient cues, competing copies of a rule split probability mass, and excess upfront text consumes finite window capacity and accelerates compaction.

Serialize information because it can change the generated result. Keep the role of adjacent content unmistakable through clear structural separation so governing instructions, task inputs, and untrusted or external outputs cannot blend together. Prefer compact canonical pointers over pasted excerpts so the active context stays sharp.

> **Example**
>
> A governing publication policy lives in one canonical document while an active task owns only the target identifier. Giving the agent the target and a link to the policy keeps context lean, whereas pasting a shortened paraphrase of the policy into every prompt wastes context and risks drifting from the governing rule.

## Recover the frame after mid-encounter compaction

Unlike humans who carry long-term schemas outside active working memory, an agent can lose earlier encounter context mid-task when its harness compacts or truncates conversation history into a summary. A compaction summary can omit governing boundaries, exact verification output, or subtle constraints while still reading fluently.

Design the environment so post-compaction recovery is deterministic rather than improvised. Provide an explicit re-reconstruction path that directs the agent to reload canonical authority and inspect live system state directly before resuming consequential work, treating retained summary claims as pointers to verify rather than self-sufficient truth.

## Make tool schemas precise for autoregressive selection

Agents invoke tools by generating structured calls from tool names, parameter schemas, and concise descriptions rather than exploring an interface visually. Ambiguous parameter names, overloaded actions, or opaque responses force the model to guess from prior training rather than actual system semantics.

Express exact inputs, side effects, authorization boundaries, and failure conditions directly in machine-readable tool definitions and return payloads. Distinguish refusal, no-op, partial execution, and completion explicitly in tool output so subsequent token generation conditions on the state that actually resulted.

> **Example**
>
> A publication tool takes an explicit target and returns whether it changed a remote system; when authorization is missing, it refuses without side effects and names the missing condition. A generic shell-execution wrapper with silent exit codes hides both the boundary and the resulting state.

## Tune repository-owned surfaces from representative encounters

Prompt, tool, and adapter effectiveness depends on the task, model, external harness, and context history. A workaround inferred from one idiosyncratic generation can burden every later encounter while fixing nothing general.

Distinguish environmental interventions from external encounter conditions. Only repository-owned surfaces—such as documentation, launchers, tool definitions, and scaffolds—are environmental interventions. External harness behaviour and runtime settings—such as model parameters, decoding policies, reasoning effort, and concurrency—belong to `participant`, `situation`, and `environment-channel` conditions that design accounts for rather than controls.

Begin with the smallest clear environment that expresses the result and boundaries. Retain a repository-owned intervention only when representative evidence shows it improves the intended effects. Keep condition-specific repairs local and remove them when their evidence no longer holds.

## Record agent assumptions in the shared hypothesis

Feed agent-specific context, compaction-recovery, and tool-execution paths—along with material model or harness assumptions—into [shared design: produce a unified design hypothesis](shared.md#produce-a-unified-design-hypothesis) without generalizing beyond tested models and harnesses. Examine the same proposed environment through [human design](human.md) as well; under [shared design: prevent cross-participant compensation](shared.md#prevent-cross-participant-compensation), an agent benefit never excuses an important undesirable environmental effect on humans.
