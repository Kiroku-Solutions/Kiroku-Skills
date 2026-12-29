# Document format

Read this before writing the first document of a session. These files are published to Gakusha as
they are, so the format is shared with that service: a field it does not expect stops the
publication.

Start every document from `assets/templates/`. The checker validates everything on this page.

## Contents

- [Fields](#fields)
- [Sources](#sources)
- [Kinds and identifiers](#kinds-and-identifiers)
- [Origins in the text](#origins-in-the-text)
- [Headings in Spanish and English](#headings-in-spanish-and-english)
- [Working files](#working-files)

## Fields

All eleven are written in every document, in this order. Fill them in yourself; ask the user
only for what you cannot find out.

| Field | Value |
|---|---|
| `id` | Unique and permanent. Never reuse or renumber one |
| `title` | Same as the main heading. Quote it: a colon breaks YAML |
| `kind` | One of the kinds below, equal to the folder that holds the file |
| `status` | `current`, `historical` or `superseded` |
| `project` | The `project` of `vocabulary.yaml` |
| `stacks` | Technologies it applies to, from the vocabulary; may be `[]` |
| `topics` | At least one, from the vocabulary. A requirement carries the topic of its module |
| `language` | `es` or `en`, the language of the text |
| `related` | Identifiers this document depends on; may be `[]` |
| `superseded_by` | Required when `status` is `superseded`, otherwise empty |
| `sources` | At least one; see below |

Directives add `level` (`mandatory` or `recommended`), `applies_to` (task types; `[]` means
all) and `modifies` (the directive it makes an exception to). Write `recommended` unless a
person said it is mandatory, because a mandatory rule is delivered to every agent.

Task types: `design`, `implement`, `fix`, `refactor`, `review`, `test`, `document`, `operate`.

`related` always points up, to the more general document: a story names its requirement, an
ADR names the requirement or constraint that motivated it, the module map names the scope.

## Sources

Each entry has exactly one of `path`, `person` or `document`.

```yaml
sources:
  - path: src/auth/recovery.ts     # relative to the project root, always with /
    commit: 51d67e53               # git log -1 --format=%h -- <path>
  - path: notes/draft.md           # not committed, or a project without Git
    date: 2026-12-28
  - person: product-owner          # the role, never a name or an email
    date: 2026-12-28
  - document: "Kickoff minutes"    # anything outside the repository, by title
    date: 2026-12-10
```

Open the file before citing it, and cite the one that proves the statement, not one that is
merely about the same subject.

A file retired while consolidating is cited as a `document`, with its path and the commit that
holds the version you compared: `document: "docs/orders.md (51d67e5)"`, and `_(origen: documento: docs/orders.md (51d67e5))_`
in the text. Without a copy of that version in Git, the path and a few words about what it was.

## Kinds and identifiers

New identifiers are `<PREFIX>-<CODE>-<NNN>`, such as `SHOP-RF-004`. The codes are the same in
both languages. Identifiers the project already uses are kept, with the prefix in front:
`HU-17` becomes `SHOP-HU-17`.

| Kind | Code | One document per |
|---|---|---|
| `scope` | `SCOPE` | project, without a number |
| `constraint` | `CON` | project, without a number |
| `limitation` | `LIM` | project, without a number |
| `non-functional-requirement` | `RNF` | requirement |
| `architecture` | `ARCH` | view; `ARCH-001-modules.md` is the module map |
| `technology` | `TECH` | technology that shapes how code is written |
| `adr` | `ADR` | decision that is hard to reverse |
| `functional-requirement` | `RF` | requirement |
| `user-story` | `HU` | story |
| `use-case` | `UC` | use case, only if the project already uses them |
| `directive` | `DIR` | rule agents must follow |
| `business-rule` | `BR` | rule of the business |
| `flow` | `FLOW` | process |
| `integration` | `INT` | external system |
| `data-model` | `DATA` | group of entities |
| `runbook` | `RUN` | operating procedure |
| `reference` | `REF` | anything that fits no other kind |

Files are named `<CODE>-<NNN>-<short-slug>.md`; the three without a number are
`scope/scope.md`, `constraint/constraints.md` and `limitation/limitations.md`.

A business rule is found by searching; a directive is always delivered. If ignoring a business
rule would cause serious harm, propose it as a directive.

## Origins in the text

`sources` covers the whole document. When a document gathers statements from several places,
the reader also needs to know which came from where, so the text says it:

```markdown
- Los datos se guardan en la UE. _(origen: persona)_
- Solo admite inicio de sesión con contraseña. _(origen: src/auth/login.ts)_
```

English documents use `_(source: ...)_`.

| Spanish | English | Meaning |
|---|---|---|
| a path | a path | that file proves it; the path is also in `sources` |
| `persona` | `person` | a person said it |
| `documento: <título>` | `document: <title>` | an external source says it |
| `delegada` | `delegated` | the user asked you to decide; the person who delegated is in `sources` |
| `pendiente` | `pending` | nobody knows yet; needs an open question in the same document |

There is no value for "I deduced it", on purpose. A deduction is an open question until
something or someone confirms it.

| Document | Where the origin is required |
|---|---|
| Scope | every list item, and every section without a list |
| Constraints, limitations, module map | every `##` section |
| Story | the benefit (`Para`) |
| Functional requirement | the acceptance criteria, once if they share it |
| Non-functional requirement | the measure |
| ADR | the context and the decision |

## Headings in Spanish and English

The templates are in Spanish. For an English project use these equivalents; the checker
recognises both.

| Spanish | English |
|---|---|
| Propósito | Purpose |
| Usuarios | Users |
| Incluye | Includes |
| No incluye | Does not include |
| Cómo se sabrá que funciona | How we will know it works |
| Condición | Condition |
| Quién la impone | Imposed by |
| A qué afecta | Affects |
| Qué no hace | What it does not do |
| Consecuencia | Consequence |
| Alternativa | Alternative |
| Cualidad | Quality |
| Medida | Measure |
| Cómo se comprueba | How it is checked |
| Responsabilidad | Responsibility |
| Alcance que cubre | Scope it covers |
| Depende de | Depends on |
| Para qué se usa | What it is used for |
| Versión | Version |
| Convenciones | Conventions |
| Qué evitar | What to avoid |
| Contexto | Context |
| Decisión | Decision |
| Alternativas | Alternatives |
| Consecuencias | Consequences |
| Criterios de aceptación | Acceptance criteria |
| Como | As |
| Quiero | I want |
| Para | So that |
| Prioridad | Priority |
| Estado | State |
| Preguntas abiertas | Open questions |
| Acordado | Agreed |
| Por desarrollar | To develop |
| Incoherencias | Inconsistencies |
| Por confirmar | To confirm |
| Consolidación | Consolidation |

| Spanish value | English value |
|---|---|
| `implementado` (needs a `path` that proves it) | `implemented` |
| `parcial` | `partial` |
| `imprescindible` | `essential` |
| `importante` | `important` |
| `deseable` | `desirable` |
| `deuda` (in `fronts.md`; `error` is the same in both) | `debt` |
| `operación` (in `fronts.md`) | `operation` |
| `pendiente` | `pending` |
| `imprescindible` | `essential` |
| `importante` | `important` |
| `deseable` | `desirable` |

`Estado` says whether the requirement is built; `status` says whether the document still
holds. A criterion states situation, action and observable result.

Open questions are the last section, present only when there are any. A document that has them is
published with them in sight, because they tell the reader what is still undecided. Only an error
keeps a document, and the ones that depend on it, from being published.

## Working files

These live in the root of the context and are not published as documents. Only `vocabulary.yaml`
goes to Gakusha, along with them.

- **`vocabulary.yaml`**: project, prefix, language, modules, topics and stacks. Reuse a topic
  before adding one, and show new ones to the user: two names for the same thing split the
  search results.
- **`plan.md`**: current level and module, agreed titles, agreed requirements still without a
  document (`- [ ] title · module · priority · state`), inconsistencies and how each was
  resolved, what is unconfirmed, areas that do not apply, questions that belong to no document,
  and the old documents being consolidated.
- **`fronts.md`**: work that no criterion covers, such as technical debt
  (`- [ ] date · type · what happens · priority`). Created only when there is something to note.
- **`index.md`**: generated by the checker. Never write it by hand.
- **`superpowers/`**: designs and plans of work in progress, only when the context lives outside
  the project. The checker does not read them as documents.
