# Topology

Documentation is a tree with links running through it. Directories contain files, files contain sections, and sections contain subsections; each contained unit is a node in one recursive hierarchy. Order gives sibling nodes a default reading path. Links create paths across branches.

[Structure](README.md) calls the design of that tree and its links **topology**. A sound topology turns local documentation into a living map that lets readers explore on demand and answer three questions without a repository-wide search:

- Where am I?
- Where does this subject belong?
- Where should I go next?

Ergonomic topology keeps useful paths close to the work. Deterministic topology gives each subject a predictable home and makes relationships explicit. Efficient topology keeps reading and editing local, avoids competing copies, and gives tools regular structure to follow. By making exploratory discovery reliable from the nearest entry document, local topology keeps [required reading](../../env/theory.md#environmental-encounter) small and intentional while connecting documentation directly to implementation and evidence.

Documentation topology works alongside code [partitioning](../../code/style/part.md): both organize files and directories by ownership boundary so each governing document lives beside the code it governs.

## Exercise the reading path

Read a documentation surface as a reader would. Start at its entry point, usually its `README.md`, and follow the path the document presents. At each link, ask whether the current document has established why the next one matters and what it will add. Then check whether the linked document begins where the previous one leaves off.

If the reader must search for a missing bridge, guess why a document belongs, or read ahead before the path makes sense, the topology is making the reader do its work. The problem is in the connection between documents.

## Build the hierarchy around the subject

Every level of the hierarchy must express a real relationship. A directory gathers one coherent subject. A file owns a coherent part of that subject. A section develops one part of its file. Children narrow or develop their parent; siblings divide the parent along distinctions readers can understand.

Order siblings along the normal path of thought. Put prerequisites before dependent material, common paths before exceptional branches, and governing material before dependent detail. Links can provide other routes without weakening the hierarchy's default path.

Documentation surfaces organize recursively by subject boundary (see [partitioning: scales](../../code/style/part.md#scales) for code module and package layout): child directories extract subjects that earn their own surface and index, peer leaf files divide one directory's subject, and `.test.md` companions stay beside their subject. Reserve `test` (case-insensitive) in documentation filenames strictly for those `.test.md` companions, and never use `test` in directory names; when testing itself is the subject, use `tst` (such as `tst.md` or `tst/`). See [lint: test companions](../quality/lint.md#test-companions) and [repository policy](../../zero/policy.md).

## Keep every surface local

Every documentation surface needs a clear owning system. Put the surface in the same folder as that owner. The folder must match the owner's conceptual and change boundary; physical proximity without shared ownership is not locality.

Use the smallest system that completely owns the subject. Move documentation upward only when the broader system owns the subject, not merely because several components use it. Shared use does not imply shared ownership.

A shared contract belongs with the interface or system that defines it; every consumer links to that owner. If no system clearly owns the contract, repair the design boundary before choosing a documentation location. Putting the contract at the repository root would hide the design problem rather than solve it.

Keep documentation with its owner, and keep shared or foundational surfaces free of reverse dependencies. Reuse does not change ownership, and consumers do not need their own copies; likewise, a shared surface must not absorb consumer-specific vocabulary, modes, or workflows, which belong in each consumer's own surface.

## Build surfaces from indexes, leaves, and companions

Once the owner is clear, the local surface has one entry point: `README.md`. The README identifies the subject, establishes the context needed to use the surface, and leads to more detailed documents when they exist.

Make the introduction before the first H2 expressive rather than enumerative. Use connected prose to explain the subject, frame why it matters, and establish the parent-level relationships readers need before choosing a path. Do not summarize every child in the introduction; the child sections below own the inventory. Keep the introduction to brief parent-level framing: because an index `README.md` permits only one H2 per direct child and no deeper headings ([lint: documentation indexes](../quality/lint.md#documentation-indexes)), normative contracts, shared definitions, and detailed specifications placed in an introduction cannot be anchored or cited independently and belong in leaves.

A README with child documents is an index. An index owns orientation and navigation; it does not absorb content owned by its descendants. Give every child document an H2 heading, one direct link, and a short description of the child's job. These sections form the inventory, and the headings and child documents must correspond one to one.

Write each child blurb in declarative prose that states the child's job and when a reader should follow it, rather than turning the blurb into a raw topic inventory of headings inside the child. Two short, clear sentences beat one sentence tangled by stacked modifiers or competing clauses. Name what the document actually does for the reader instead of echoing its title or treating it as a passive container, and let sibling blurbs show how they relate along the reading path instead of repeating one mechanical template (see [house style: balance repetition and variation](../style/house.md#balance-repetition-and-variation) and [house style: prefer prose to lists](../style/house.md#prefer-prose-to-lists)).

A leaf owns the detailed content for its subject and does not organize child documents. Every leaf is owned by exactly one index, which supplies the leaf's parent context and primary route. Other documents may link to the leaf, but cross-links do not create ownership.

Index and leaf are exclusive roles: no document should attempt to be both. When a surface has child documents, its index provides the ergonomic and efficient mechanism for traversal and exploration. Move detailed content into leaves instead of mixing that content into the index.

A small surface can remain entirely in its README. Add a leaf when a subject needs independent depth, a distinct path to use, or a stable target—or when keeping deep reference or internal detail inside a required-reading entry surface would burden every reader's context budget. Length alone is not a reason to split a document, and avoiding another file is not a reason to combine unrelated jobs.

A structured format can define a **companion** whose exact path binds it to another repository file. A companion supports or validates its owner without becoming another authority or ordinary navigation child. The format must define discovery, structure, and validation precisely; otherwise make the content a leaf with an index entry. For example, [test: store tests beside their subject](../quality/tst.md#store-tests-beside-their-subject) binds `guide.test.md` to `guide.md` and `parser.test.md` to `parser.rs` when each pair occupies the same directory.

## Give each document one clear job

A document needs one centre of gravity. Different jobs create different reading paths. For example, a document may orient readers to a subject, build a model or preserve rationale, guide a task or recovery, fix exact boundaries, or carry understanding across versions.

The jobs are design tools, not a mandatory taxonomy or rigid templates. Combine jobs when they serve one coherent use. Separate jobs when they need different entry conditions, reading orders, depths, or maintenance boundaries.

Layer depth without splitting the truth. An entry document provides enough context to choose the next path. A deeper document develops that context without contradicting or quietly replacing what the reader has already learned.

## Build paths with links

Hierarchy gives every document a home. Links make the hierarchy usable for more than one path. A link can lead upward to broader context, downward to deeper detail, or sideways to related concepts, procedures, implementation, and evidence.

Target the smallest section that satisfies the relationship. The surrounding sentence states whether the target supplies navigation, authority, prerequisite knowledge, rationale, or evidence. The [house style: write useful links](../style/house.md#write-useful-links) section governs link wording and within-document consistency.

A link extends local meaning; it does not replace local meaning. Keep a condition, warning, consequence, default, or result at the point where readers need it. Repeat the minimum context required for correct use, then link to the governing source for depth. Write the repetition as an application of that source, not as a second definition.

## Compose from one authority

Reference, generation, and projection let several documents use one governing source. Reference links a dependent document to the source. Generation derives regular facts or structures from the source. Projection selects and reshapes the source for another path or level of abstraction.

Reference must leave enough context at the point of use. Generation must name a canonical input and use a reproducible transformation. Projection must preserve provenance, scope, and status. None of the three mechanisms creates a second authority.

Purposeful repetition can make a document locally sufficient, including repeating essential boundaries on a required-reading surface so they remain in force before retrieval or after context compaction, provided the repetition links its governing owner and introduces no second authority. Semantic duplication cannot: multiple apparently governing versions will eventually compete or drift.

## Change the whole topology

A path or anchor can be an interface for readers, tools, and external documents. Moving, renaming, splitting, merging, generating, or removing one node can therefore affect the whole graph around it.

Before the change, inventory the node's parent, children, sibling order, inbound links, outbound links, anchors, generated views, and external consumers. During the change, update entry points and dependent links. Preserve an explicit redirect or mapping when compatibility requires a stable path, and make the former source unambiguously obsolete.

After the change, follow the paths in both directions. Readers and authors must still reach the content from its broader context, and the content must still reach the right dependencies. Validate tools, tests, diagnostics, and generated views that treat paths or anchors as structured inputs.

## Recognize topology failures

Topology has failed when its shape creates work or uncertainty instead of removing them.

For example, topology can fail through:

- **Distance:** A central warehouse puts documentation far from the systems and work it governs. Incidental locality puts content nearby even though it belongs to a different conceptual or change boundary.
- **Missing routes:** A taxonomy without a path classifies information without leading through a real decision or task. An orphan node has no useful route from its local entry point or back to broader context.
- **One giant node:** Unrelated jobs and depths are forced through the same surface.
- **Competing copies:** Several nodes appear to govern the same content.
- **Meaning at a distance:** Essential conditions or consequences are scattered across a chain of links.
- **Rigid or unstable structure:** Rigid symmetry mirrors code or a template without helping readers. An unstable path breaks links, anchors, tools, or compatibility without an explicit transition.

Recurring difficulty placing or connecting documentation can expose a poorly defined system boundary. Inspect the governed design before adding hierarchy or links to hide the confusion.
