#!/usr/bin/env python3
"""Tiny, stdlib-only parser for the limited YAML subset Atlas governance
files use. This is NOT a general YAML parser -- no anchors, aliases, flow
style (`{}`/`[]`), multi-document streams, or block scalars (`|`/`>`).

Supported subset (see docs/atlas/governance-files.md for the full spec):
  - top-level and nested mappings via 2-space indentation
  - block sequences of scalars or mappings, introduced with "- "
  - scalar values: strings (quoted or bare), ints, floats, true/false/null
  - the empty flow collections "[]" and "{}" (the only flow-style accepted)
  - '#' starts a comment (unless inside a quoted string)
  - blank lines are ignored

Every file Atlas ships in this subset is also valid standard YAML, so a
PyYAML-based tool can read it too -- Atlas just doesn't require PyYAML to be
installed to read its own governance files.

Raises AtlasYamlError with a line-numbered message on anything outside the
subset, so invalid governance files fail with a clear error instead of being
silently misparsed.
"""
import re
import sys


class AtlasYamlError(ValueError):
    def __init__(self, message, line_no=None, line_text=None):
        self.line_no = line_no
        self.line_text = line_text
        if line_no is not None:
            message = f"line {line_no}: {message}"
            if line_text is not None:
                message += f"\n    {line_text.rstrip()}"
        super().__init__(message)


_SCALAR_TRUE = {"true", "True", "TRUE", "yes", "on"}
_SCALAR_FALSE = {"false", "False", "FALSE", "no", "off"}
_SCALAR_NULL = {"null", "Null", "NULL", "~", ""}


def _strip_comment(line):
    """Remove a trailing '#...' comment unless it's inside quotes."""
    in_squote = in_dquote = False
    for i, ch in enumerate(line):
        if ch == "'" and not in_dquote:
            in_squote = not in_squote
        elif ch == '"' and not in_squote:
            in_dquote = not in_dquote
        elif ch == "#" and not in_squote and not in_dquote:
            if i == 0 or line[i - 1] in (" ", "\t"):
                return line[:i]
    return line


def _parse_scalar(raw):
    s = raw.strip()
    if s == "[]":
        return []
    if s == "{}":
        return {}
    if len(s) >= 2 and s[0] == '"' and s[-1] == '"':
        return s[1:-1]
    if len(s) >= 2 and s[0] == "'" and s[-1] == "'":
        return s[1:-1]
    if s in _SCALAR_TRUE:
        return True
    if s in _SCALAR_FALSE:
        return False
    if s in _SCALAR_NULL:
        return None
    try:
        return int(s)
    except ValueError:
        pass
    try:
        return float(s)
    except ValueError:
        pass
    return s


def _indent_of(line):
    return len(line) - len(line.lstrip(" "))


def _tokenize(text):
    """Yield (line_no, indent, content) for each non-blank, non-comment line.
    Rejects tabs used for indentation, which YAML also forbids."""
    tokens = []
    for i, raw in enumerate(text.splitlines(), start=1):
        if "\t" in raw[: len(raw) - len(raw.lstrip(" \t"))]:
            raise AtlasYamlError("tab characters are not allowed for indentation",
                                 i, raw)
        stripped = _strip_comment(raw).rstrip()
        if stripped.strip() == "":
            continue
        if stripped.strip() == "---":
            continue
        indent = _indent_of(stripped)
        if indent % 2 != 0:
            raise AtlasYamlError(
                "indentation must be a multiple of 2 spaces", i, raw)
        tokens.append((i, indent, stripped.strip(), raw))
    return tokens


def _parse_block(tokens, pos, indent):
    """Parse a mapping or sequence starting at tokens[pos] with the given
    indent level. Returns (value, next_pos)."""
    if pos >= len(tokens):
        return None, pos

    line_no, cur_indent, content, raw = tokens[pos]
    if cur_indent != indent:
        raise AtlasYamlError(
            f"unexpected indentation (expected {indent} spaces, got {cur_indent})",
            line_no, raw)

    if content.startswith("- "):
        return _parse_sequence(tokens, pos, indent)
    return _parse_mapping(tokens, pos, indent)


def _parse_sequence(tokens, pos, indent):
    items = []
    while pos < len(tokens):
        line_no, cur_indent, content, raw = tokens[pos]
        if cur_indent != indent:
            break
        if not content.startswith("- "):
            break
        rest = content[2:].strip()
        if ":" in rest and not rest.startswith(('"', "'")):
            # inline "- key: value" starts a mapping item at indent+2,
            # reusing this same line as the first mapping key.
            key, _, val = rest.partition(":")
            sub_tokens = list(tokens)
            sub_tokens[pos] = (line_no, indent + 2, f"{key.strip()}: {val.strip()}", raw)
            value, pos = _parse_mapping(sub_tokens, pos, indent + 2)
            items.append(value)
        else:
            items.append(_parse_scalar(rest))
            pos += 1
    return items, pos


def _parse_mapping(tokens, pos, indent):
    result = {}
    while pos < len(tokens):
        line_no, cur_indent, content, raw = tokens[pos]
        if cur_indent != indent:
            break
        if content.startswith("- "):
            break
        if ":" not in content:
            raise AtlasYamlError(
                f"expected 'key: value' or 'key:', got: {content!r}", line_no, raw)
        key, _, val = content.partition(":")
        key = key.strip()
        val = val.strip()
        if not key:
            raise AtlasYamlError("empty key", line_no, raw)
        pos += 1
        if val == "":
            # nested block follows, if more indented
            if pos < len(tokens) and tokens[pos][1] > indent:
                child_indent = tokens[pos][1]
                value, pos = _parse_block(tokens, pos, child_indent)
            else:
                value = None
            result[key] = value
        else:
            result[key] = _parse_scalar(val)
    return result, pos


def loads(text):
    """Parse Atlas's YAML subset from a string. Raises AtlasYamlError on
    anything outside the supported subset."""
    tokens = _tokenize(text)
    if not tokens:
        return {}
    base_indent = tokens[0][1]
    if base_indent != 0:
        raise AtlasYamlError("top-level content must not be indented",
                             tokens[0][0], tokens[0][3])
    value, pos = _parse_block(tokens, 0, 0)
    if pos != len(tokens):
        line_no, _, _, raw = tokens[pos]
        raise AtlasYamlError("unexpected content (bad indentation?)", line_no, raw)
    return value


def load_file(path):
    with open(path, encoding="utf-8") as fh:
        return loads(fh.read())


if __name__ == "__main__":
    # Small CLI for manual/CI checking: exits 0 + prints repr on success,
    # exits 1 + prints the error on failure.
    if len(sys.argv) != 2:
        print("usage: atlas_yaml_lite.py <file.yml>", file=sys.stderr)
        sys.exit(2)
    try:
        data = load_file(sys.argv[1])
    except AtlasYamlError as e:
        print(f"INVALID: {sys.argv[1]}: {e}", file=sys.stderr)
        sys.exit(1)
    except OSError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
    print(f"VALID: {sys.argv[1]}")
    print(repr(data))
