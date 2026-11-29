# MATLAB and Simulink design

## ADR-MATLAB-001 — Analyze saved source offline

The MATLAB reader uses the MATLAB grammar in the existing pinned
`tree-sitter-language-pack==0.11.0`. The `matlab` extra selects that package.
`qml` and `all` already select it. Objective-C retains the visible directive
branch for shared `.m` files, `.mm` retains its existing route, and explicit
remaps take precedence. MATLAB statements must pass the grammar and source
admission checks. The parser records immediate ownership, exact spelling and
source locations before building conservative lexical relationships. Package
and private path segments constrain the corpus lookup. Ambiguous indexing,
runtime object dispatch and computed names have no resolved targets.

The Simulink reader uses bounded ZIP, JSON and XML readers in the Python standard
library. It follows literal internal Open Packaging Conventions relationships
to the diagram and its saved systems. The older XML model/library and newer
JSON diagram with split XML systems both contribute the same fact shapes.
Archive members remain in memory. Member paths, expansion, counts, depth,
duplicate identities and unsafe XML constructs are checked before accepting a
file. A model, its blocks and ports own stable identities within the saved
archive. Directed signal edges start at the saved source port and reach every
supported destination. Subsystem boundary edges require unique saved ports.

A supported Stateflow machine/instance record anchors its saved chart to a
unique block path. Explicitly identified MATLAB function declarations within
a chart are retained with archive member provenance. Stateflow execution and
transition evaluation remain outside this profile.
[Stateflow MATLAB functions](https://www.mathworks.com/help/stateflow/api/stateflow.emfunction.html)

MathWorks documents the compressed model package, the model reference contract,
and the difference between saved source and active variant selection. The
precise JSON and XML member layout is an observed file profile and is tested
with synthetic packages. MATLAB calls and model callbacks are never executed.
[Save Models](https://www.mathworks.com/help/simulink/ug/save-models.html) ·
[Function declarations](https://www.mathworks.com/help/matlab/ref/function.html) ·
[MATLAB name precedence](https://www.mathworks.com/help/matlab/matlab_prog/function-precedence-order.html) ·
[Model references](https://www.mathworks.com/help/simulink/slref/find_mdlrefs.html)

The upstream MATLAB proposal informed review of lexical call boundaries. This
implementation uses the language pack already shipped by the fork and adds its
own model pipeline. [Graphify upstream PR #4836](https://github.com/Graphify-Labs/graphify/pull/4836)

## ADR-MATLAB-002 — Resolve against the admitted corpus

`extract_matlab` and `extract_simulink` produce file-owned facts independently.
The extraction facade separates those facts before generic language resolution
and rejoins the resulting nodes and edges before graph assembly. Saved references
remain literal metadata. The separate resolver emits inferred edges only for
eligible unique targets. For example, a library link uses the saved path within
one admitted library and a model reference uses its exact file name. A literal
MATLAB S-function name or supported workspace initializer can identify an admitted
MATLAB declaration. Missing toolboxes, dynamic expressions and ambiguous names
remain unresolved. Workspace references respect the saved source type. Display sanitization follows lookup.
[Model workspace sources](https://www.mathworks.com/help/simulink/ug/specify-source-for-data-in-model-workspace.html)

The AST cache salts the content key with a language-specific epoch, effective
suffix, root-relative file owner and explicit remap identity. Thus identical
bytes in two files cannot borrow each other's names or scopes. The existing
global AST epoch and unrelated cache formats remain unchanged. When inputs are
added, modified, removed or excluded, the existing extract and watcher paths
refresh the admitted MATLAB/Simulink slice using warm per-file syntax caches.
They do not borrow model source candidates from a previous graph. Fatal source
diagnostics prevent publication before graph/manifest updates even when the
requested refresh otherwise accepts shrinkage. Successful input files can retain
their independent syntax cache entries.

Lookup covers literal saved references, source-visible declarations and a bounded
set of supported static call shapes. Analysis does not establish compiled port
types, active variants, evaluated dictionary values, arbitrary MATLAB path
precedence or numerical behavior. Use a root-scoped update for these project IDs.
See the [diagnostic contract](ERRORS.md) and [acceptance matrix](PLAN.md).

## ADR-MATLAB-003 — Locate reviewed product evidence offline

The R2026b catalog names documented products and their selected API or saved
library spellings. The MATLAB resolver applies it after its existing lexical
and corpus lookup gates. Eligible local files include scripts and exact
qualified paths, with conservative case-folded shadow checks to account for
case-insensitive hosts. The saved Simulink pass uses the exact SourceBlock
value and declines product attribution if the project supplies the library
root. A Stateflow product witness requires both the saved Chart type and
verified chart ownership. The ordinary MATLAB Function block does not
establish a Stateflow product dependency.

A direct assignment from MATLAB's `load` returns data to the assigned
variable and preserves other source-visible bindings. No-output or uncertain
workspace-changing calls retain the conservative guard.
[MATLAB load forms](https://www.mathworks.com/help/matlab/ref/load.html)

Each observed use attaches a source-owned witness of kind `matlab_product`
through `uses_matlab_product`.
MATLAB calls and explicit imports preserve parsed line and byte column.
Library and chart witnesses preserve the archive member and line. A library
witness also carries the UTF-8 literal as `symbol_base64`, so saved
line breaks survive display sanitation. IDs
incorporate the owner, match and site so distinct evidence survives both
ordinary and source-relationship storage. The new MATLAB-only cache epoch
retires entries without call columns and shadow evidence. The Simulink
syntax cache and existing IDs stay compatible. Product attribution runs
after cache read and uses the existing cohort refresh and rejection policy.

This catalog is a positive evidence profile. Known shared implementations
with an explicit documented association carry a shared ownership marker.
Unqualified ambiguous names, generic object methods, runtime dispatch,
dynamic MATLAB paths and uncataloged names are outside that evidence.
A positive match does not determine availability,
licensing, or whether a simulation actually exercises the site. The
independent native oracle is used only in validation. MathWorks also
documents limits around shared libraries and missing toolboxes.
[Dependency Analyzer](https://www.mathworks.com/help/matlab/ref/dependencyanalyzer-app.html) ·
[Per-file dependency analysis](https://www.mathworks.com/help/simulink/slref/dependencies.toolboxdependencyanalysis.html) ·
[MATLAB file and product analysis](https://www.mathworks.com/help/matlab/ref/matlab.codetools.requiredfilesandproducts.html)

### Four-matrix state-space calls

The bare `ss` name remains outside the name-only catalog. A separate
signature witness recognizes four explicit positional matrix expressions
with a literal numeric feedthrough or a direct `zeros` call with one or
two positional dimensions. Text options, cell expansion, and ambiguous
feedthrough variables provide no signature witness. The numeric
feedthrough distinguishes the constructor from the four-argument MPC
conversion form, whose preview options are text.
[Control System Toolbox constructor](https://www.mathworks.com/help/control/ref/ss.html) ·
[MPC conversion overload](https://www.mathworks.com/help/mpc/ref/mpc.ss.html)

Lexical bindings and admitted project candidates can override the name.
An admitted classdef or class-folder method named `ss` also vetoes the
inference. The same checks apply to `zeros` when it supplies the numeric
witness. Graphify records the signature and source location as inferred
evidence. It does not infer argument runtime types or attribute generic
methods such as `bode` and `pole` by spelling. The MATLAB-only cache epoch
advances to 3 because old call facts lack constructor evidence. The parser
normalizes CRLF before parsing so a continued matrix call has the same
physical line and byte column in either saved newline style.

## Shared seams

The extractor facade retains dispatch, aggregation and source-tier stamping.
The CLI and watcher retain discovery, failure gating and publication. Their
MATLAB additions are one registry/cache boundary, one language partition and a
refresh/guard at the existing output owner. The existing owners remain subject to these increment ceilings. Cohesive
extraction of their responsibilities remains separate under their migration
boundaries.


The following measurements describe the original INC-MATLAB-01 checkpoint;
INC-MATLAB-05 records renewed current-source measurements below.

| File | Owner | Base / increment ceiling (physical lines) | Reason |
| --- | --- | ---: | --- |
| `graphify/extract.py` | Extractor facade | 11,978 / 12,012 | Dispatch, raw-cache key and source partition |
| `graphify/detect.py` | Discovery | 3,248 / 3,251 | Archive admission and word-count bypass |
| `graphify/cli.py` | CLI publication | 5,575 / 5,582 | Existing incremental selection and failure gate |
| `graphify/watch.py` | Watcher publication | 3,444 / 3,439 | Language refresh and guard; semantic document selection moves to a pure helper |
| `tests/test_extract.py` | Extractor regressions | 6,631 / 6,643 | Existing shared-suffix contract and the additive source-format witness |
| `tests/test_languages.py` | Language fixture contracts | 6,408 / 6,441 | Mixed-source ownership on warm cache |

The watcher still owns the read and failure policy. The pure document helper
receives the accepted graph and source identity adapter and returns the same
selection before incremental dispatch. Existing semantic-document watcher
regressions characterize its role and ordering.

## INC-MATLAB-05 — Current upstream composition

Current Graphify0.9.123 owns accepted CLI context through `saved_graph`, and
the watcher keeps its typed semantic-document and borrowed-context helpers.
Model-source exclusion consumes those same accepted node records and uses the
caller's validated identity frame, including copied project roots. The current
native resolution and ProductPublication owners remain authoritative; model
refresh does not resurrect earlier plain-set document/context implementations.

The extractor keeps both language-specific model salts and the existing Astro
refresh bypass in worker and facade paths. Original source/preread ownership,
AST61 and Qt35 remain intact. The shared `.m` epoch4/Simulink epoch1 key is an
independent namespace; a merge does not discard either parent's cache reasons.
The optional `matlab` extra adds no new locked package/version or global/SDK
installation. Native CI retains its current inventory and admits MATLAB grammar
before model tests; core and artifact-only admission remain separate.

No new diagnostic family is introduced by this composition. Existing malformed
source/unsupported-root diagnostics reject before publication. Recovery and
integrity failures retain the current publication owner's diagnostics and
accepted-product rollback. Updated assistant guidance preserves source facts
and uncertainty without interpreting saved structure as native execution.

### Shared `.m` source admission

The source selector reads at most 256 KiB and supplies only a language hint;
the actual producer remains the declaration authority. A bounded token pass
hides MATLAB/C comments and quoted text, shell/preprocessor payloads and
MATLAB function-handle forms. Objective-C declarations after native prefixes
and attributes retain their visible names. The ordinary `.mm` and explicit
language-remap owners remain unchanged.

Percent is ambiguous between MATLAB comments and C operators. When that mask
can hide a native mechanism, the mandatory Objective-C grammar may inspect
only the same bounded prefix. An error-free tree containing an actual native
declaration or protocol expression can supply the hint; no facts escape that
fallback. Missing, malformed or partial parser results remain inconclusive.
No SDK, corpus execution, dependency or diagnostic family is introduced.

Shared effective `.m` keys advance from salt 3 to 4, retaining the prior epoch's
constructor rationale. This retires any accepted misclassification at identical
package/source bytes without changing model identities, SLX 1, global AST 61,
Qt 35 or unrelated/semantic caches. The failure test derives the real current-4
destination, proves replacement was attempted, retains old bytes and temporary
cleanup, then verifies repaired retry and stable repeat. Selector uncertainty
does not itself publish output; actual source errors retain the existing
diagnostic and accepted-product recovery owners.

The integration owner renews the inherited size exceptions below for this
cohesive merge. Each component retains its existing responsibility; before a
later extraction, characterize its public entry, mutable-state lifetime, source
identity and persistence failure ordering. Additional growth requires renewed
measurement and owner review. Generated outputs and deliberate corpus inputs
retain their existing exclusions.

| Current file | Physical lines | Review ceiling | Owner / focused extraction path |
| --- | ---: | ---: | --- |
| `graphify/extract.py` | 15,420 | 15,500 | Facade dispatch, model cache and bounded shared-suffix admission; characterize IO/grammar/failure semantics before extracting the cohesive selector if dialect responsibilities grow |
| `graphify/detect.py` | 3,408 | 3,500 | Discovery and binary-model admission; retain current corpus/ignore owner |
| `graphify/cli.py` | 6,616 | 6,700 | Accepted graph and CLI publication; characterize saved-context read/failure before extracting it |
| `graphify/watch.py` | 4,380 | 4,400 | Watcher context/cohort/publication; keep typed semantic/context helpers and one persistence owner |
| `tests/test_extract.py` | 6,905 | 7,000 | Shared dispatch and source-witness characterization; split by owning language only in a later preparatory change |
| `tests/test_languages.py` | 6,555 | 6,600 | Existing mixed-language fixture compatibility; preserve its corpus setup and parser profiles |
| `tests/test_4978_reconcile_cost.py` | 553 | 560 | Cost/meaning hypothesis owner; retain shared frozen-graph and real-IO setup before a separate test extraction |
