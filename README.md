# Kiroku-Skills

Two agent skills that keep what a project has agreed and what its code does in step.

| Skill | What it does |
|---|---|
| [`alpha`](skills/alpha/SKILL.md) | Defines a project, from its purpose down to each user story, by analysing its code or interviewing you. It writes short, checkable documents in a `context/` folder: scope, constraints, limitations, requirements, technologies, decisions (ADRs) and stories |
| [`delta`](skills/delta/SKILL.md) | Picks the next piece of pending work from `context/`, builds or fixes it through [superpowers](https://github.com/obra/superpowers), and updates `context/` when it closes |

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
   three options with their reasons.
3. **Build.** `delta` hands superpowers the agreed criteria, the rules of the project and the
   standards that apply. If a criterion turns out to be wrong, it stops and asks.
4. **Close.** Each criterion gets a check, the requirement gets its real state, and the documents that
   cite changed code are reviewed.

## Requirements

- Python 3 with [PyYAML](https://pypi.org/project/PyYAML/), for the checker of `alpha`
- Git
- The superpowers plugin, recommended for `delta`. Without it, `delta` follows a shorter route

## Installation

Install both skills side by side, because `delta` uses the checker of `alpha`. A link keeps them up to
date with this repository.

| Agent | Folder for your skills |
|---|---|
| Claude Code | `~/.claude/skills/` |
| Codex | `~/.agents/skills/` |

Windows (PowerShell), from the root of this repository:

```powershell
$skills = "$HOME\.claude\skills"   # Codex: "$HOME\.agents\skills"
New-Item -ItemType Directory -Force $skills | Out-Null
foreach ($name in "alpha", "delta") {
    New-Item -ItemType Junction -Path "$skills\$name" -Target "$PWD\skills\$name"
}
```

macOS and Linux:

```bash
skills=~/.claude/skills   # Codex: ~/.agents/skills
mkdir -p "$skills"
ln -s "$PWD/skills/alpha" "$PWD/skills/delta" "$skills/"
```

Then talk to your agent in English or Spanish: "map this project", "what should we build next?",
"¿qué sigue?".

## Checking a context folder

```bash
python skills/alpha/scripts/check_context.py path/to/context --project-root path/to/project --write-index
```

It validates the documents, warns when cited code has changed, and regenerates `index.md`.

## Development

```bash
python -m unittest discover -s tests
```

## About Gakusha

Some texts and options mention Gakusha, a knowledge server of Kiroku Solutions. It is optional: both
skills work the same without it.

## License

[MIT](LICENSE)
