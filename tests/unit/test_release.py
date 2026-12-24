"""Release guards: version agreement, README commands and doc links."""

import re
import tomllib
from pathlib import Path
from urllib.parse import unquote

import typer.core
import typer.main

import parakh
from parakh.cli import app

ROOT = Path(__file__).resolve().parents[2]
FENCE = re.compile(r"^\s*(```|~~~)")
INLINE_CODE = re.compile(r"`[^`\n]*`")
LINK = re.compile(r"\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
RUN_PARAKH = re.compile(
    r"\buv\s+run\s+(?:-\S+\s+(?:\S+\s+)?)*?parakh\s+([^\s|;&]+)(?:\s+([^\s|;&]+))?"
)


def _doc_files() -> list[Path]:
    files = [ROOT / "README.md", ROOT / "CONTRIBUTING.md", ROOT / "scenarios" / "README.md"]
    files += sorted((ROOT / "docs").rglob("*.md"))
    missing = [f.relative_to(ROOT).as_posix() for f in files if not f.exists()]
    assert not missing, f"required docs missing: {missing}"
    return files


def test_version_matches_pyproject() -> None:
    data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert parakh.__version__ == data["project"]["version"]
    assert parakh.__version__ == "0.1.0"


def test_readme_commands_exist() -> None:
    group = typer.main.get_command(app)
    assert isinstance(group, typer.core.TyperGroup)
    commands = group.commands
    problems: list[str] = []
    in_fence = False
    checked = 0
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    for line in text.splitlines():
        if FENCE.match(line):
            in_fence = not in_fence
            continue
        if not in_fence:
            continue
        for m in RUN_PARAKH.finditer(line):
            word, sub = m.group(1), m.group(2)
            if word.startswith("-"):
                continue
            checked += 1
            cmd = commands.get(word)
            if cmd is None:
                problems.append(f"unknown command: parakh {word} ({line.strip()})")
            elif (
                isinstance(cmd, typer.core.TyperGroup)
                and sub
                and not sub.startswith("-")
                and sub not in cmd.commands
            ):
                problems.append(f"unknown subcommand: parakh {word} {sub} ({line.strip()})")
    assert checked >= 1, "no `uv run parakh <command>` found in README fenced blocks"
    assert not problems, "\n".join(problems)


def _links(path: Path) -> list[str]:
    targets: list[str] = []
    in_fence = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if FENCE.match(line):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        line = INLINE_CODE.sub("", line)
        for m in LINK.finditer(line):
            targets.append(m.group(1))
    return targets


def test_doc_links_resolve() -> None:
    broken: list[str] = []
    for doc in _doc_files():
        for target in _links(doc):
            if target.startswith(("http:", "https:", "mailto:", "#")):
                continue
            rel = unquote(target.split("#", 1)[0])
            if not rel:
                continue
            if not (doc.parent / rel).exists():
                broken.append(f"{doc.relative_to(ROOT).as_posix()}: {target}")
    assert not broken, "broken links:\n" + "\n".join(broken)


def test_links_include_the_outer_target_of_a_badge(tmp_path: Path) -> None:
    doc = tmp_path / "d.md"
    doc.write_text('[![alt](img.svg)](LICENSE) and [b](x.md "t")\n', encoding="utf-8")
    assert _links(doc) == ["img.svg", "LICENSE", "x.md"]
