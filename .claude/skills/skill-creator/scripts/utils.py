"""Shared utilities for skill-creator scripts."""

import re
from pathlib import Path


def _strip_quotes(value):
    """Strip a single pair of matching surrounding quotes, if present."""
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ('"', "'"):
        return value[1:-1]
    return value


def parse_frontmatter(text):
    """Parse simple SKILL.md YAML frontmatter using only the standard library.

    SKILL.md frontmatter is a flat ``key: value`` mapping (name, description,
    license, allowed-tools, metadata, compatibility). This validator only reads
    the string fields (name/description/compatibility) and the set of top-level
    keys, so a full YAML engine is unnecessary.

    Behavior:
    - Top-level ``key: value`` lines become string values (surrounding quotes
      stripped). A key with an empty inline value becomes ``None``.
    - A key followed by indented lines (a nested block such as ``metadata:`` or a
      list under ``allowed-tools:``) gets a dict placeholder value -- enough to
      record the key and to fail the ``isinstance(..., str)`` checks the way PyYAML
      would for the fields that must be plain strings.
    - Blank lines and ``#`` comments are ignored.
    - A malformed top-level line (no colon) raises ``ValueError``.
    """
    result = {}
    current_key = None
    for raw_line in text.splitlines():
        stripped = raw_line.strip()
        # Ignore blank lines and comments
        if not stripped or stripped.startswith('#'):
            continue
        # Indented lines belong to the most recent top-level key (nested block)
        if raw_line[0] in (' ', '\t'):
            if current_key is not None:
                result[current_key] = {}
            continue
        # Top-level key line: "key: value" (key must not contain a colon)
        m = re.match(r'^([^:\s][^:]*):(.*)$', raw_line)
        if not m:
            raise ValueError(f"malformed line: {raw_line!r}")
        key = m.group(1).strip()
        value = m.group(2).strip()
        current_key = key
        # Empty inline value: either an empty scalar (None) or the header of a
        # nested block, in which case a following indented line overwrites it.
        result[key] = None if value == '' else _strip_quotes(value)
    return result


def parse_skill_md(skill_path: Path) -> tuple[str, str, str]:
    """Parse a SKILL.md file, returning (name, description, full_content)."""
    content = (skill_path / "SKILL.md").read_text()
    lines = content.split("\n")

    if lines[0].strip() != "---":
        raise ValueError("SKILL.md missing frontmatter (no opening ---)")

    end_idx = None
    for i, line in enumerate(lines[1:], start=1):
        if line.strip() == "---":
            end_idx = i
            break

    if end_idx is None:
        raise ValueError("SKILL.md missing frontmatter (no closing ---)")

    # Parse frontmatter with the same stdlib parser used by quick_validate so the
    # two modules decode identical frontmatter to identical values.
    frontmatter_text = "\n".join(lines[1:end_idx])
    frontmatter = parse_frontmatter(frontmatter_text)

    # Only accept plain string values; nested blocks (dict) or empty scalars
    # (None) leave the field as an empty string, matching the previous behavior.
    name_value = frontmatter.get("name", "")
    name = name_value if isinstance(name_value, str) else ""

    description_value = frontmatter.get("description", "")
    description = description_value if isinstance(description_value, str) else ""

    return name, description, content
