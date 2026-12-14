import ast
import re
from dataclasses import dataclass
from pathlib import Path

@dataclass(frozen=True)
class Repair:
    documentation_file: str
    symbol: str
    old_value: str
    new_value: str
    line_number: int
    old_line: str
    new_line: str

def _literal_default(source: str, function_name: str, parameter: str):
    if source is None:
        return None
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return None
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == function_name:
            args = node.args
            positional = list(args.posonlyargs) + list(args.args)
            defaults = [None] * (len(positional) - len(args.defaults)) + list(args.defaults)
            for arg, default in zip(positional, defaults):
                if arg.arg == parameter and default is not None:
                    try:
                        value = ast.literal_eval(default)
                    except (ValueError, TypeError):
                        return None
                    if isinstance(value, (str, int, float, bool)) or value is None:
                        return repr(value)
            for arg, default in zip(args.kwonlyargs, args.kw_defaults):
                if arg.arg == parameter and default is not None:
                    try:
                        value = ast.literal_eval(default)
                    except (ValueError, TypeError):
                        return None
                    if isinstance(value, (str, int, float, bool)) or value is None:
                        return repr(value)
    return None

def _parse_signature(signature: str):
    if not signature or not signature.startswith("("):
        return {}
    try:
        node = ast.parse("def _f" + signature + ":\n    pass\n").body[0]
    except (SyntaxError, ValueError):
        return {}
    args = node.args
    positional = list(args.posonlyargs) + list(args.args)
    defaults = [None] * (len(positional) - len(args.defaults)) + list(args.defaults)
    result = {}
    for arg, default in zip(positional, defaults):
        if default is not None:
            try:
                val = ast.literal_eval(default)
            except (ValueError, TypeError):
                continue
            if isinstance(val, (str, int, float, bool)) or val is None:
                result[arg.arg] = repr(val)
    for arg, default in zip(args.kwonlyargs, args.kw_defaults):
        if default is not None:
            try:
                val = ast.literal_eval(default)
            except (ValueError, TypeError):
                continue
            if isinstance(val, (str, int, float, bool)) or val is None:
                result[arg.arg] = repr(val)
    return result

def propose_default_value_repairs(repo: Path, base: str, head: str, findings):
    """Conservative MVP: replace one unambiguous old default on a line describing a default."""
    import subprocess
    repairs = []
    for finding in findings:
        if finding.change_type != "signature_changed":
            continue
        old = subprocess.run(
            ["git", "-C", str(repo), "show", f"{base}:{finding.source_file}"],
            capture_output=True, text=True
        )
        new = subprocess.run(
            ["git", "-C", str(repo), "show", f"{head}:{finding.source_file}"],
            capture_output=True, text=True
        )
        if old.returncode or new.returncode:
            continue
        old_sig = _find_signature(old.stdout, finding.symbol)
        new_sig = _find_signature(new.stdout, finding.symbol)
        if not old_sig or not new_sig:
            continue
        old_defaults, new_defaults = _parse_signature(old_sig), _parse_signature(new_sig)
        changed = [(p, old_defaults[p], new_defaults[p]) for p in old_defaults.keys() & new_defaults.keys()
                   if old_defaults[p] != new_defaults[p]]
        if len(changed) != 1:
            continue
        parameter, old_value, new_value = changed[0]
        # Restrict to simple string values for this first repair milestone.
        try:
            old_text, new_text = ast.literal_eval(old_value), ast.literal_eval(new_value)
        except (ValueError, SyntaxError):
            continue
        if not isinstance(old_text, str) or not isinstance(new_text, str):
            continue
        doc_path = repo / finding.documentation_file
        if not doc_path.is_file():
            continue
        lines = doc_path.read_text(encoding="utf-8").splitlines()
        # Restrict the edit to the exact Markdown section that produced the finding.
        from self_healing_docs.parsers.markdown_parser import parse_markdown
        sections = parse_markdown(doc_path, finding.documentation_file)
        section = next((s for s in sections
                        if s.heading == finding.section_heading and s.start_line == finding.section_start_line), None)
        if section is None:
            continue
        section_start = section.start_line - 1
        section_end = section_start + len(section.text.splitlines())
        eligible = []
        for index in range(section_start, min(section_end, len(lines))):
            line = lines[index]
            if re.search(r"\b(default|defaults|defaulting)\b", line, re.IGNORECASE):
                if old_text in line and line.count(old_text) == 1:
                    eligible.append((index, line))
        if len(eligible) != 1:
            continue
        index, old_line = eligible[0]
        new_line = old_line.replace(old_text, new_text, 1)
        if new_line != old_line:
            repairs.append(Repair(finding.documentation_file, finding.symbol, old_text, new_text,
                                  index + 1, old_line, new_line))
    # Deduplicate identical repairs and reject conflicting proposals.
    unique_repairs = {}

    for repair in repairs:
        key = (
            repair.documentation_file,
            repair.line_number,
        )

        if key in unique_repairs:
            if unique_repairs[key] != repair:
                raise ValueError(
                    f"Conflicting repairs for {key}"
                )
            continue

        unique_repairs[key] = repair

    return list(unique_repairs.values())

def _find_signature(source: str, symbol: str):
    # Current Phase 1 supports public module-level functions only for auto-repair.
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return None
    if "." in symbol:
        return None
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == symbol:
            from self_healing_docs.parsers.python_parser import signature
            return signature(node)
    return None

def apply_repairs(repo: Path, repairs):
    changed_files = set()
    for repair in repairs:
        path = repo / repair.documentation_file
        lines = path.read_text(encoding="utf-8").splitlines()
        index = repair.line_number - 1
        if index >= len(lines) or lines[index] != repair.old_line:
            raise ValueError(f"Documentation changed since analysis: {repair.documentation_file}:{repair.line_number}")
        lines[index] = repair.new_line
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        changed_files.add(repair.documentation_file)
    return sorted(changed_files)
