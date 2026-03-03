"""
memory.py
---------
Loads previously recorded analysis markdown files from the analyses/ directory
and injects them as context into the agent's system prompt or conversation.

Expected markdown format: see analyses/ANALYSIS_FORMAT.md
"""

import re
from pathlib import Path
from typing import Optional

ANALYSES_DIR = Path(__file__).parent.parent / "analyses"


def load_all_analyses(factory_code: Optional[str] = None) -> str:
    """
    Load all analysis markdown files, optionally filtered by factory code.

    Args:
        factory_code: if given (e.g. "TY"), only load files whose frontmatter
                      contains `factory: TY` (case-insensitive).

    Returns:
        Combined string of all matching analysis contexts.
    """
    md_files = sorted(ANALYSES_DIR.glob("*.md"))
    # Exclude the format spec itself
    md_files = [f for f in md_files if f.name != "ANALYSIS_FORMAT.md"]

    results: list[str] = []
    for path in md_files:
        content = path.read_text(encoding="utf-8")
        if factory_code:
            code = factory_code.upper()
            # Check frontmatter for matching factory
            frontmatter = _extract_frontmatter(content)
            if frontmatter.get("factory", "").upper() != code:
                continue
        results.append(f"### [{path.stem}]\n\n{content}")

    if not results:
        label = f" for factory '{factory_code}'" if factory_code else ""
        return f"(No previous analyses found{label}.)"

    header = f"## Previous Analysis Context ({len(results)} file(s))\n\n"
    return header + "\n\n---\n\n".join(results)


def load_analysis_file(filename: str) -> str:
    """Load a specific analysis file by name (with or without .md extension)."""
    if not filename.endswith(".md"):
        filename += ".md"
    path = ANALYSES_DIR / filename
    if not path.exists():
        raise FileNotFoundError(f"Analysis file not found: {path}")
    return path.read_text(encoding="utf-8")


def list_analyses(factory_code: Optional[str] = None) -> list[dict]:
    """
    List available analyses with frontmatter metadata.

    Returns list of dicts: {filename, factory, date, dataset, title}
    """
    md_files = sorted(ANALYSES_DIR.glob("*.md"))
    md_files = [f for f in md_files if f.name != "ANALYSIS_FORMAT.md"]

    records = []
    for path in md_files:
        content = path.read_text(encoding="utf-8")
        fm = _extract_frontmatter(content)
        if factory_code and fm.get("factory", "").upper() != factory_code.upper():
            continue
        # Extract first H1/H2 heading as title
        title_match = re.search(r"^#{1,2}\s+(.+)$", content, re.MULTILINE)
        records.append(
            {
                "filename": path.name,
                "factory": fm.get("factory", ""),
                "date": fm.get("date", ""),
                "dataset": fm.get("dataset", ""),
                "title": title_match.group(1) if title_match else path.stem,
            }
        )
    return records


def build_context_prompt(factory_code: Optional[str] = None) -> str:
    """
    Build a context block to prepend to agent messages when previous analyses exist.
    """
    analyses_text = load_all_analyses(factory_code)
    if analyses_text.startswith("(No previous"):
        return ""

    return (
        "You have access to the following previously recorded analysis notes. "
        "Use them as background knowledge and to avoid repeating work already done. "
        "If a relevant finding exists, reference it.\n\n"
        + analyses_text
        + "\n\n---\n\n"
    )


# ── helpers ───────────────────────────────────────────────────────────────────

def _extract_frontmatter(content: str) -> dict[str, str]:
    """Extract YAML-style frontmatter between --- delimiters."""
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n", content, re.DOTALL)
    if not match:
        return {}
    fm: dict[str, str] = {}
    for line in match.group(1).splitlines():
        if ":" in line:
            key, _, value = line.partition(":")
            fm[key.strip()] = value.strip()
    return fm
