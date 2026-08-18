#!/usr/bin/env python3
"""
Quick validation script for skills - minimal version
"""

import sys
import os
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


def validate_skill(skill_path):
    """Basic validation of a skill"""
    skill_path = Path(skill_path)

    # Check SKILL.md exists
    skill_md = skill_path / 'SKILL.md'
    if not skill_md.exists():
        return False, "SKILL.md not found"

    # Read and validate frontmatter
    content = skill_md.read_text()
    if not content.startswith('---'):
        return False, "No YAML frontmatter found"

    # Extract frontmatter
    match = re.match(r'^---\n(.*?)\n---', content, re.DOTALL)
    if not match:
        return False, "Invalid frontmatter format"

    frontmatter_text = match.group(1)

    # Parse frontmatter (minimal stdlib parser; see parse_frontmatter)
    try:
        frontmatter = parse_frontmatter(frontmatter_text)
        if not isinstance(frontmatter, dict):
            return False, "Frontmatter must be a YAML dictionary"
    except ValueError as e:
        return False, f"Invalid YAML in frontmatter: {e}"

    # Define allowed properties
    ALLOWED_PROPERTIES = {'name', 'description', 'license', 'allowed-tools', 'metadata', 'compatibility'}

    # Check for unexpected properties (excluding nested keys under metadata)
    unexpected_keys = set(frontmatter.keys()) - ALLOWED_PROPERTIES
    if unexpected_keys:
        return False, (
            f"Unexpected key(s) in SKILL.md frontmatter: {', '.join(sorted(unexpected_keys))}. "
            f"Allowed properties are: {', '.join(sorted(ALLOWED_PROPERTIES))}"
        )

    # Check required fields
    if 'name' not in frontmatter:
        return False, "Missing 'name' in frontmatter"
    if 'description' not in frontmatter:
        return False, "Missing 'description' in frontmatter"

    # Extract name for validation
    name = frontmatter.get('name', '')
    if not isinstance(name, str):
        return False, f"Name must be a string, got {type(name).__name__}"
    name = name.strip()
    if name:
        # Check naming convention (kebab-case: lowercase with hyphens)
        if not re.match(r'^[a-z0-9-]+$', name):
            return False, f"Name '{name}' should be kebab-case (lowercase letters, digits, and hyphens only)"
        if name.startswith('-') or name.endswith('-') or '--' in name:
            return False, f"Name '{name}' cannot start/end with hyphen or contain consecutive hyphens"
        # Check name length (max 64 characters per spec)
        if len(name) > 64:
            return False, f"Name is too long ({len(name)} characters). Maximum is 64 characters."

    # Extract and validate description
    description = frontmatter.get('description', '')
    if not isinstance(description, str):
        return False, f"Description must be a string, got {type(description).__name__}"
    description = description.strip()
    if description:
        # Check for angle brackets
        if '<' in description or '>' in description:
            return False, "Description cannot contain angle brackets (< or >)"
        # Check description length (max 1024 characters per spec)
        if len(description) > 1024:
            return False, f"Description is too long ({len(description)} characters). Maximum is 1024 characters."

    # Validate compatibility field if present (optional)
    compatibility = frontmatter.get('compatibility', '')
    if compatibility:
        if not isinstance(compatibility, str):
            return False, f"Compatibility must be a string, got {type(compatibility).__name__}"
        if len(compatibility) > 500:
            return False, f"Compatibility is too long ({len(compatibility)} characters). Maximum is 500 characters."

    return True, "Skill is valid!"

if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python quick_validate.py <skill_directory>")
        sys.exit(1)
    
    valid, message = validate_skill(sys.argv[1])
    print(message)
    sys.exit(0 if valid else 1)