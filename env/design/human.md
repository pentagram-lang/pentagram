# Human design

Within [environment design](README.md), human design applies [shared design](shared.md) to the mechanisms specific to human encounters. [Theory: human schema activation](../theory.md#human-schema-activation) explains how environmental cues shape human interpretation, recall, and action selection, while actual execution through interfaces, tools, and procedures determines what human actions permit or produce and supplies the observations that confirm or revise those schemas.

Start from shared design first; most improvements to an environment's structure and execution benefit humans and agents together. Apply the principles below where human cognition, perception, and interactive work impose requirements beyond the shared baseline.

## Support human schema activation and working memory

Humans carry durable domain experience across encounters while working within limited active working memory. Environmental cues work best when they activate recognizable schemas instead of forcing humans to memorize opaque identifiers or fragile sequences.

Present the active decision first and reveal secondary detail when it becomes useful. Preserve consistent cues across transitions between documentation, commands, and output so a human who pauses or returns later can re-orient immediately without rebuilding the task from memory.

> **Example**
>
> A migration workflow spans checking whether migration is needed, running the transformation, inspecting a partial failure, and verifying the active state. Naming each phase in the same domain vocabulary across the guide and command output lets the human orient at any step without translating between documentation terms and tool jargon.

## Keep interactive work controllable and legible

Humans work interactively, shift attention between tasks, and suffer cognitive fatigue when interfaces hide progress or flood them with repetitive alerts. Keep interactive flows interruptible and clearly paced: surface consequential choices at the moment of commitment, confirm long-running or blocking execution visibly so stalls remain distinguishable from work in progress, and keep ordinary paths calm so warnings retain their force.

## Design for every applicable human

Accessibility is a condition of successful design, not a repair for a nominal design that already excludes humans. The environment must remain perceivable, operable, understandable, and robust for the range of humans and access methods covered by the intent.

Begin with the barriers faced by humans who would otherwise be excluded. Preserve the same governed system across different means of access, but do not force uniform presentation or interaction when a different path removes a barrier. Familiarity and consistency should reduce learning work without freezing a design that evidence shows is inadequate.

> **Example**
>
> A diagnostic that distinguishes warning from failure only by colour excludes humans who cannot rely on colour alone. Adding an explicit status term preserves the same meaning across access paths—for example, in visual, spoken, and plain-text output.

## Record human assumptions in the shared hypothesis

Feed human-specific interaction paths, schema expectations, and accessibility requirements into [shared design: produce a unified design hypothesis](shared.md#produce-a-unified-design-hypothesis), marking unsupported beliefs about human prior knowledge or attention as assumptions. Examine the same proposed environment through [agent design](agent.md) as well; under [shared design: prevent cross-participant compensation](shared.md#prevent-cross-participant-compensation), a human benefit never excuses an important undesirable environmental effect on agents.
