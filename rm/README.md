# Subtractive design

Within [Pentagram](../README.md), subtractive design keeps the repository limited to what the current system requires across code and documentation (as well as supporting surfaces such as configuration and workspace state).

The French writer and aviator Antoine de Saint-Exupéry offered this formulation in his 1939 memoir _Wind, Sand and Stars_:

> "Perfection is achieved, not when there is nothing more to add, but when there is nothing left to take away."

## Design through subtraction

Subtractive design is the primary tool for every repository change.

Saint-Exupéry's engineers worked through generations of calculation and drawing, refining form until joints and wings disappeared into a unified whole and the machine could disappear behind its function.

Use the same discipline for new designs and repairs to old ones. Every repository change is a demand to re-evaluate what is truly essential.

Determine what must be maintained, added, and reshaped; then use subtraction to remove everything else. Repeat the process as needed. The goal is not emptiness. The goal is a tool whose parts work together so naturally that the final system works in flawless harmony without any traces of accidental complexity.

## Repair what supports the defect

A defect is rarely isolated to its immediate visible symptom; it usually signals that surrounding structure supporting the defect needs to be reshaped or removed. Trace what enabled the defect and repair the surface as a whole through simplification and subtraction rather than patching the symptom in place.

## Remove what no longer serves

Remove unused or outdated material across code and documentation (as well as supporting surfaces such as configuration and workspace artifacts). When a requirement changes, remove what served the old requirement unless it still serves a current one. Do not leave old support competing with the present system, and subtract material that duplicates another authority as a second specification or adds unwarranted prescriptive guidance where clear description suffices ([description and guidance](../doc/meaning/guidance.md)).

## Verify removals

Verify removals against live non-test callers and remaining references across the repository. Test-only references or uncalled exports do not justify keeping unused production code (such as unreferenced symbols or settings); remove them together with any tests that exist solely to exercise them.

Prefer ignore-respecting search (`rg` or harness search tools) for reference scans so ignored paths do not distort results. Reserve uncommitted run-once Python scripts in `.tmp/` for programmatic or multi-step residue verification that search alone cannot express. Treat script output as provisional evidence; the scripts themselves are not repository code.

## Do not build for a future need

Do not add or preserve repository material—whether code, documentation, or supporting surfaces such as configuration and workspace artifacts—solely for a future need. Keep future work in the project system or other appropriate provisional storage until the need is current and its shape is understood.

A possible future is not a present contract. Let a real requirement justify each addition when it arrives.

## Apply subtraction at every scale

The same discipline applies at every scale, from a single expression or rule to a whole subsystem. Remove what obscures the current purpose without removing what that purpose requires.
