"""Check a context folder. Exit code: 0 valid, 1 with errors, 2 cannot run."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

try:
    import yaml  # noqa: F401
except ModuleNotFoundError:
    print("PyYAML is required. Install it with: python -m pip install pyyaml", file=sys.stderr)
    sys.exit(2)

from context_model import load_context
from context_report import readiness, render_index
from context_rules import redact, run_rules


def _use_utf8() -> None:
    # Windows consoles default to a legacy code page that cannot print every title.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def resolve_project_root(context_root: Path, given: Path | None) -> Path | None:
    if given:
        return given
    context_root = context_root.resolve()
    return context_root.parent if context_root.name == "context" else None


def main(argv: list[str] | None = None) -> int:
    _use_utf8()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("context", type=Path, help="folder that holds the documents")
    parser.add_argument("--project-root", type=Path,
                        help="project the sources belong to; default: the parent of context/")
    parser.add_argument("--published", type=Path,
                        help="Gakusha content folder, to use its vocabulary and identifiers")
    parser.add_argument("--ready", action="store_true",
                        help="list the documents that can be copied to Gakusha")
    parser.add_argument("--write-index", action="store_true", help="regenerate index.md")
    args = parser.parse_args(argv)

    for folder in (args.context, args.project_root, args.published):
        if folder and not folder.is_dir():
            print(f"The folder does not exist: {folder}", file=sys.stderr)
            return 2

    ctx = load_context(args.context, args.published)
    findings = run_rules(ctx, resolve_project_root(args.context, args.project_root))
    for f in sorted(findings, key=lambda f: (f.level, f.path, f.line)):
        print(redact(f"{f.level.upper()} {f.path}:{f.line} {f.message} → {f.fix}"))
    if args.ready:
        paths = {d.id: d.rel for d in ctx.documents}
        for name, reasons in readiness(ctx, findings).items():
            status = f"HELD {name} {' '.join(reasons)}" if reasons else f"READY {name} {paths[name]}"
            print(redact(status))
    if args.write_index:
        (args.context / "index.md").write_text(render_index(ctx, findings), encoding="utf-8",
                                               newline="\n")
    errors = sum(f.level == "error" for f in findings)
    print(f"{len(ctx.documents)} documents, {errors} errors, {len(findings) - errors} warnings")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
