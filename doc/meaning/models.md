# Models

Within [meaning](README.md), isolated true claims still leave readers holding an inventory of facts they cannot easily reason from ([theory](theory.md)). A **model** turns those facts into a small, coherent working account in the reader's mind—supporting whatever reasoning the subject requires, whether explaining how something works, comparing alternatives, diagnosing a breakdown, or working out unfamiliar cases.

[Claims](claims.md) keeps individual propositions inspectable, and [equations](equations.md) gives selected relationships exact mathematical form when prose leaves ambiguity. Useful models do not come from dumping everything known about a subject onto a page; they are constructed deliberately through [subtractive design](../../rm/README.md) until only the elements and relationships that change reasoning remain.

## What makes a model work

A model works when a reader can reason with it directly—working forward from conditions to conclusions, or backward from an observation to its cause—and reach sound answers on cases the text never listed.

Every working model rests on three pieces acting together:

- **Elements:** the smallest set of concepts, distinctions, or parts that actually changes the reasoning. Too few leave real differences unexplained; too much incidental detail overflows working memory.
- **Relationships:** whatever connects those elements so a reader can infer conclusions rather than memorizing isolated facts—for example, cause and effect, containment, dependence, transformation, invariants, or trade-offs.
- **Boundaries and limits:** where normal patterns shift or break down, what assumptions hold, and where the abstraction stops being faithful so readers never extrapolate through guesswork.

## Construct a working model

Good models rarely emerge right on the first pass. Treat construction as an iterative cycle—drafting a small model quickly, testing it against real cases, and looping back to reshape earlier steps whenever reasoning breaks down or disagrees with the subject:

1. **Clarify the subject and the reasoning it supports.** Name what lies inside versus outside scope and what questions, comparisons, or judgements readers need the model to handle. The same subject calls for different models depending on the reasoning required; note any external dependencies whose effects cross the boundary while linking their meaning to their owner rather than duplicating authority.

2. **Choose the smallest set of concepts that changes answers.** Keep only the distinctions that alter conclusions and subtract everything else. Define what each concept covers and excludes using stable names shared across related surfaces ([terminology](../style/terminology.md)); a list of nouns is an inventory, not a model.

3. **State how the concepts relate and constrain one another.** Spell out the relationships that support inference—for example, causation, hierarchy, dependence, transformation, invariants, or trade-offs—and keep primary definitions or facts distinct from conclusions derived by rule ([claims: give each governing claim one authority](claims.md#give-each-governing-claim-one-authority)). Expose hidden factors whenever omitting them would steer a reader's reasoning wrong. When identical present conditions yield different outcomes depending on what happened before, include explicit state carrying that relevant history, along with what changes it and what stays invariant across transitions.

4. **Mark breakdown cases, assumptions, and limits.** Show where normal patterns break, collide, or stop applying. Name consequential assumptions and trade-offs where they shape the account ([theory: grounds of knowledge](theory.md#grounds-of-knowledge)), state what variation the model intentionally leaves open, and mark where the abstraction stops being reliable so readers know when to look deeper.

5. **Pick the lightest representation that exposes the structure.** Express the model in whatever form makes its relationships easiest to inspect and apply—for example, prose, a table, a diagram, or [equations](equations.md) when exact formal derivation pays off. No notation can rescue a missing concept or a contradictory relationship.

6. **Test the model for both derivability and correspondence.** Work through concrete cases—including boundary counterexamples and at least one case that played no part in constructing the model ([house style: show the system](../style/house.md#show-the-system)). First check **derivability**: whether an answer follows using only what the written model states, without guesswork or bolted-on caveats. Then check **correspondence**: whether that derived answer matches the subject—observation, testing, or measurement for descriptive models, or governing authority, upstream constraints, and real consequences for normative ones ([theory: grounds of knowledge](theory.md#grounds-of-knowledge)). Whenever reasoning stalls, keeps accumulating "except when..." caveats, or predicts an answer that fails against evidence or authority, return to an earlier step and repair the concepts, relationships, or limits instead of patching around a broken model with more prose.

Repeat the cycle until concrete cases both derive cleanly without bolted-on exceptions and hold against evidence or authority, and nothing left in the model can be removed without losing an answer readers need.

> **Example**
>
> Suppose you are documenting how a tool resolves configuration settings. An early draft lists twenty flags and environment variables—an inventory readers cannot reason from. Applying the cycle strips it to three layers (built-in defaults, a config file, and command-line flags) ordered by one precedence rule where higher layers override lower ones and absent keys fall through. Testing a case not used to build the draft—an explicit empty value passed on the command line—reveals that the draft predicts a fallthrough while observing the tool shows an override, exposing a missing distinction between "unset" and "set to empty" and sending you back to sharpen the concepts so readers can predict every override without memorizing special cases.

## Keep models aligned across scales

A subject often appears at several depths or views—for example, a brief overview beside a deep reference, or an external view beside an internal one. Shallower views can omit detail, yet every depth must share the same core concepts and relationships so deeper reading sharpens the reader's model instead of contradicting it.

Local soundness does not guarantee safe composition. When separate models meet at a shared boundary, verify that their concepts, assumptions, and names agree across the seam so reasoning does not fail where neither local account looked wrong.
