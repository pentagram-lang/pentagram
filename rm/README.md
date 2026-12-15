# Subtractive design

Within [Pentagram](../README.md), subtractive design keeps the repository limited to what the current system requires. It applies across code, documentation, configuration, manifests, and workspace hygiene.

The French writer and aviator Antoine de Saint-Exupéry offered this formulation in his 1939 memoir _Wind, Sand and Stars_:

> "Perfection is achieved, not when there is nothing more to add, but when there is nothing left to take away."

## Design through subtraction

Subtractive design is the primary tool for every repository change.

Saint-Exupéry's engineers worked through generations of calculation and drawing, refining form until joints and wings disappeared into a unified whole and the machine could disappear behind its function.

Use the same discipline for new designs and repairs to old ones. Every repository change is a demand to re-evaluate what is truly essential.

Determine what must be maintained, added, and reshaped; then use subtraction to remove everything else. Repeat the process as needed. The goal is not emptiness. The goal is a tool whose parts work together so naturally that the final system works in flawless harmony without any traces of accidental complexity.

## Repair without accretion

Keep repairs bounded to the stated scope and current contracts. Do not treat a defect or review finding as an invitation to add unrelated expansions, speculative safeguards, or unrequired obligations.

Repair a surface as a whole through simplification and subtraction where possible, rather than piling on competing wrappers, defensive branches, patches, or caveats across iterations. When replacing an implementation, interface, or setting, remove the old path instead of leaving competing support behind.

## Remove what no longer serves

Remove code, documentation, configuration, manifests, and workspace artifacts that are unused or outdated. When a requirement changes, remove what served the old requirement unless it still serves a current one. Do not leave old support competing with the present system.

## Verify removals

Verify removals against live non-test callers and remaining references across the repository. Test-only references or uncalled exports do not justify keeping unused production code, symbols, or settings; remove them together with any tests that exist solely to exercise them.

Prefer ignore-respecting search (`rg` or harness search tools) for reference scans so ignored paths do not distort results. Reserve uncommitted run-once Python scripts in `.tmp/` for programmatic or multi-step residue verification that search alone cannot express. Treat script output as provisional evidence; the scripts themselves are not repository code.

## Do not build for a future need

Do not add or preserve code, documentation, configuration, manifests, or workspace artifacts solely for a future need. Keep future work in the project system or other appropriate provisional storage until the need is current and its shape is understood.

A possible future is not a present contract. Let a real requirement justify each addition when it arrives.

## Apply subtraction at every scale

The same discipline applies at every scale, from a line of code, setting, or sentence to a whole subsystem. Remove what obscures the current purpose without removing what that purpose requires.
