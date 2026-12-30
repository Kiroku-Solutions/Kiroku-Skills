# Musubi

Two agent skills that keep what a project has agreed and what its code does in step.

*Musubi* (結び) is Japanese for a tie or a bond. Here it ties the agreement to the code: `alpha` defines
what is agreed, `delta` takes it to the code, and the `context/` folder is the knot between them.

| Skill | What it does |
|---|---|
| [`alpha`](skills/alpha/SKILL.md) | Defines a project, from its purpose down to each user story, by analysing its code or interviewing you. It writes short, checkable documents in a `context/` folder: scope, constraints, limitations, requirements, technologies, decisions (ADRs) and stories |
| [`delta`](skills/delta/SKILL.md) | Picks the next piece of pending work from `context/`, or opens a new one with its requirement, builds or fixes it through [superpowers](https://github.com/obra/superpowers), and updates `context/` when it closes |

## How they work together

```mermaid
flowchart LR
    you([You]) -->|code, ideas, answers| alpha
    alpha -->|defines| context[(context/)]
    context -->|pending work and criteria| delta
    delta -->|what is settled,<br/>plus your installed standards| superpowers
    superpowers -->|design, plan, tests| code[Code]
    code -->|evidence for each criterion| delta
    delta -->|state and sources| context
    delta -.->|the agreement has to change| alpha
```

1. **Define.** Ask your agent to map the project or to define an idea. `alpha` goes level by level and
   asks only what the code cannot prove.
2. **Choose.** Ask "what's next?". `context/index.md` lists the pending work, and `delta` proposes up to
   three options with their reasons. If you ask for something new, it agrees a short requirement with you
   first, even when `alpha` has not reached that level.
3. **Build.** `delta` hands superpowers the agreed criteria, the rules of the project and the
   standards that apply. If a criterion turns out to be wrong, it stops and asks.
4. **Close.** Each criterion gets a check, the requirement gets its real state, and the documents that
   cite changed code are reviewed.

## Requirements

- Git
- Python 3 with [PyYAML](https://pypi.org/project/PyYAML/), for the checker of `alpha`:
  `python -m pip install pyyaml`
- [superpowers](https://github.com/obra/superpowers), recommended for `delta`. Without it, `delta`
  follows a shorter route. It is installed separately in each agent, as shown below

## Installation

Choose your agent. Each one installs `alpha` and `delta` together, because `delta` uses the checker of
`alpha`.

| Agent | How it is installed |
|---|---|
| [Claude Code](#claude-code) | Plugin |
| [Codex](#codex) | Plugin |
| [Antigravity CLI](#antigravity-cli) | Plugin |
| Any of them, to work on the skills | [Links to a clone](#links-to-a-clone) |

### Claude Code

Inside a session:

```text
/plugin marketplace add Kiroku-Solutions/Musubi
/plugin install musubi@kiroku
/plugin install superpowers@claude-plugins-official
/reload-plugins
```

To update, from a terminal, and then start a new session:

```bash
claude plugin marketplace update kiroku
claude plugin update musubi@kiroku
```

### Codex

From a terminal:

```bash
codex plugin marketplace add Kiroku-Solutions/Musubi
codex plugin add musubi@kiroku
```

For superpowers, open `/plugins` inside Codex, search for it and install it. Start a new session
afterwards.

To update, refresh the marketplace and add the plugin again:

```bash
codex plugin marketplace upgrade kiroku
codex plugin add musubi@kiroku
```

### Antigravity CLI

```bash
agy plugin install https://github.com/Kiroku-Solutions/Musubi
agy plugin install https://github.com/obra/superpowers
```

To update, run the same commands again.

### Links to a clone

For working on the skills: the agent reads them from your clone, so `git pull` updates them. Do not
combine this with the plugin in the same agent, or each skill will appear twice.

| Agent | Folder for your skills |
|---|---|
| Claude Code | `~/.claude/skills/` |
| Codex, Antigravity CLI | `~/.agents/skills/` |

Windows (PowerShell), from the root of this repository:

```powershell
$skills = "$HOME\.claude\skills"   # Other agents: "$HOME\.agents\skills"
New-Item -ItemType Directory -Force $skills | Out-Null
foreach ($name in "alpha", "delta") {
    New-Item -ItemType Junction -Path "$skills\$name" -Target "$PWD\skills\$name"
}
```

macOS and Linux:

```bash
skills=~/.claude/skills   # Other agents: ~/.agents/skills
mkdir -p "$skills"
ln -s "$PWD/skills/alpha" "$PWD/skills/delta" "$skills/"
```

## Usage

Open your agent in the folder of the project and talk to it in English or Spanish. It picks the skill
from what you ask:

| You want to | Say, for example | Skill |
|---|---|---|
| Document an existing project | "map this project", "mapea este repositorio" | `alpha` |
| Turn an idea into a definition | "I have an idea and want to define it", "tengo una idea y quiero aterrizarla" | `alpha` |
| Record or change a decision or requirement | "document this decision", "documenta esta decisión" | `alpha` |
| Retire old docs that `context/` replaces | "consolidate the documentation", "limpia los docs viejos" | `alpha` |
| Know what to build next | "what should we build next?", "¿qué sigue?" | `delta` |
| Add something new | "let's add coupons", "quiero agregar cupones" | `delta` |
| Build, fix or close something | "build SHOP-RF-005", "corrige este error" | `delta` |

Start with `alpha`, which creates `context/`, and continue with `delta`. Commit `context/` with the code
if you want your team to share it: it is plain Markdown and YAML, so each person can use a different
agent.

To call a skill by name:

| Agent | Command |
|---|---|
| Claude Code, plugin | `/musubi:alpha`, `/musubi:delta` |
| Claude Code, links | `/alpha`, `/delta` |
| Codex | Type `$` and choose the skill, or open `/skills` |
| Antigravity CLI | `/alpha`, `/delta` |

## Checking a context folder

```bash
python skills/alpha/scripts/check_context.py path/to/context --project-root path/to/project --write-index
```

It validates the documents, warns when cited code has changed, and regenerates `index.md`.

## Checking the old documentation

```bash
python skills/alpha/scripts/project_docs.py path/to/context --project-root path/to/project
```

It lists the documents and agent files outside the context, whether Git holds a copy of each one, what
still uses them, and the links that lead nowhere. It only reads: `alpha` uses it when you ask it to
consolidate, and you decide what is deleted and what is backed up first.

## Development

```bash
python -m unittest discover -s tests
claude plugin validate .
```

The manifests in `.claude-plugin/` serve Claude Code and Codex, and the one in `.antigravity-plugin/`
serves Antigravity. They have no `version` on purpose: in Claude Code, each commit on `main` counts as
an update.

## About Gakusha

Some texts mention Gakusha, a knowledge service of Kiroku Solutions where the documents of a context
can be published. It is optional: both skills work the same without it.

## License

[MIT](LICENSE)
