# Criteria

Within [quality](README.md), documentation quality judges whether a complete documentation surface is clearly correct across two separate conditions: correctness and clarity. For correctness, the surface must accurately describe its subject within its stated scope and status and follow the governing standards. For clarity, intended readers must be able to find, understand, and use the information. Clear prose can state something false, and an accurate statement can still be difficult to use. A surface is not clearly correct when either condition fails.

## Use the pillar standards

Use [meaning](../meaning/README.md) for what the documentation says and what readers may rely on. Use [structure](../structure/README.md) for how documentation is arranged and connected. Use [style](../style/README.md) for how documented meaning is expressed. Apply [subtractive design](../../rm/README.md) to keep the surface limited to what its subject and intended use require, removing unnecessary complexity, volume, indirection, and duplication.

The documentation contract comes from these standards and from documentation local to the subject. A local document can state a narrower convention or contract for the surface it owns, but it must state that scope directly. Each pillar's README leads to the detailed standards.

Judge the text against that contract, the subject it describes, and the stated reader use. Project records, private conversation, and author memory do not supply meaning that the documentation does not state.

Violations of [meaning](../meaning/README.md), [structure](../structure/README.md), [style](../style/README.md), and [subtractive design](../../rm/README.md) are correctness problems. A document must correctly match the Pentagram documentation contract in what it says, how it is arranged, and how it is expressed. Clarity problems often hide incorrect meaning and are often caused by incorrect structure or style. Correct meaning, structure, and style do not guarantee clarity.

## Judge the complete surface

Judge the complete surface against its stated reader use and the documentation contract, starting with the entry document and following its reading path. Include every document and section that path presents, along with the links and structure that connect them, and any bound companion that supports or validates the surface even when topology does not make it an ordinary navigation child. A claim can be accurate while the surface still fails because its route is broken or its warning arrives after the action it governs; a surface can be easy to read and still fail when its claims contradict its subject or the documentation contract.

A bound test companion holds committed, permanent-for-now tests rather than an exhaustive suite for every reader outcome ([test: design test coverage](tst.md#design-test-coverage)). Judge the companion by whether its tests are valid and whether recurring risk justifies committing, keeping, or removing them under [subtractive design](../../rm/README.md); leaving an outcome without a committed test is not by itself a defect, and overall evidence adequacy belongs under [weigh adequate evidence](#weigh-adequate-evidence).

Do not require detail merely because it could be useful. An omission is a problem only when the stated reader use cannot be understood or carried out without it, or when the documentation contract requires it. Correct meaning cannot compensate for unusable structure or style. Clear presentation cannot compensate for false meaning.

## Weigh adequate evidence

Evidence adequacy is proportional to risk—the consequence of reader failure and the uncertainty about correctness or clarity—and reading-path reach across the surface. Higher consequence, higher uncertainty, or broader reach across dependent reading paths requires stronger evidence. Positive evidence does not itself assess risk: state the material consequence and uncertainty even when existing evidence supports the surface.

Documentation tests and independent reviews are not default evidence. Exhaust cheaper mechanical checks and direct inspection first; include a test or review only when the material evidence it can add, relative to existing evidence, justifies its authoring, maintenance, time, and compute cost. Choose the smallest evidence set that makes the complete evidence adequate, and stop when further work cannot materially change the judgement.

Evidence must address the condition being judged. A lint result supports only the mechanical rules the linter checks. A subagent test observes an agent-reader encounter rather than a human study and supports only its assertions under its recorded conditions; existing evidence of human reading can still contribute within its observed scope. A review supports only its recorded subject and quality coverage.

The quality judgement is a pass only when adequate evidence supports both correctness and clarity across the complete surface. It is a fail when evidence establishes a contract violation or a clarity problem that prevents the stated use; a valid in-scope violation—including one observed in a stochastic subagent trial—is a failure, not contradictory evidence cancelled by a passing run. It is otherwise inconclusive when material evidence is missing, contradictory, or too weak to decide.
