#!/usr/bin/env python3
"""Report a project's Riverpod setup and likely rule breaks as JSON
(read-only, Python 3 stdlib only).

Run from the Dart or Flutter project root, or pass --project DIR. Prints one
JSON object to stdout:

  versions        resolved versions from pubspec.lock (null if not resolved)
  sdk             the pubspec.yaml environment sdk constraint and its lower bound
  style           "codegen", "manual", "mixed" or "none", with the counts behind it
  legacy          counts of pre-3.0 APIs in lib/ (see references/migration.md)
  riverpod_lint   "plugin" (analysis_options.yaml, 3.1+), "custom_lint" (before 3.1) or null
  findings        up to 50 {rule, file, line, snippet} entries; findings_total has the full count
  warnings        rules from the riverpod skill that apply to this project

Finding rules (generated *.g.dart / *.freezed.dart files are skipped):

  read-in-build               ref.read( directly in the build() of a ConsumerWidget,
                              HookConsumerWidget or ConsumerState, outside any closure
  read-notifier-in-build      the same, but reading `.notifier`; often harmless when the
                              notifier is only used in callbacks, but reading it in the
                              callback itself is clearer
  read-in-provider            ref.read( directly in a Notifier build(), a provider
                              initializer closure or an @riverpod function
  family-without-autodispose  a manual .family provider without .autoDispose or
                              isAutoDispose: true (codegen families auto-dispose unless
                              keepAlive: true, so they are skipped)

The build() rules are text heuristics, so treat each finding as a candidate.
They don't follow helper methods that take a WidgetRef, Consumer(builder:)
closures, or ref.read( inside string interpolation.

Exit codes: 0 report printed; 2 no pubspec.yaml in the project directory;
3 no pubspec.lock found (run `flutter pub get` or `dart pub get` first).
"""
import argparse
import json
import re
import sys
from pathlib import Path

PACKAGES = ["riverpod", "flutter_riverpod", "hooks_riverpod", "riverpod_annotation", "riverpod_generator", "riverpod_lint", "custom_lint", "flutter_hooks"]
MAX_FINDINGS = 50
WORKSPACE_RESOLUTION = re.compile(r"^resolution:[ \t]*(?:workspace|'workspace'|\"workspace\")[ \t]*(?:#[^\n]*)?$", re.M)
WIDGET_BASES = {"ConsumerWidget", "HookConsumerWidget", "ConsumerState"}
NOTIFIER_BASE = re.compile(r"^(?:AutoDispose)?(?:Family)?(?:Async|Stream)?Notifier$|^_\$\w+$")
INITIALIZER_PROVIDERS = r"(?:Provider|FutureProvider|StreamProvider|StateProvider|StateNotifierProvider|ChangeNotifierProvider)"
CONTROL = {"if", "for", "while", "switch", "catch"}
OPENERS, CLOSERS = "([{", ")]}"


def version_tuple(v):
    core = v.split("+")[0].split("-")[0]
    return tuple(int(x) for x in re.findall(r"\d+", core)[:3])


def find_lock(project, pubspec):
    """Use the package's own lock or the outer root's shared workspace lock."""
    if (project / "pubspec.lock").exists():
        return project / "pubspec.lock"
    if not WORKSPACE_RESOLUTION.search(pubspec):
        return None
    for directory in project.parents:
        parent_spec = directory / "pubspec.yaml"
        if not parent_spec.is_file() or WORKSPACE_RESOLUTION.search(parent_spec.read_text()):
            continue
        lock = directory / "pubspec.lock"
        return lock if lock.is_file() else None
    return None


def read_lock(text):
    packages, current = {}, None
    for line in text.splitlines():
        m = re.match(r"^  ([a-z0-9_]+):$", line)
        if m:
            current = packages.setdefault(m[1], {})
            continue
        if not line.startswith("    ") or current is None:
            if line and not line.startswith(" "):
                current = None
            continue
        m = re.match(r'^    (dependency|version): "?([^"]+)"?$', line)
        if m:
            current[m[1]] = m[2]
    return packages


def sdk_constraint(pubspec):
    """The environment sdk constraint (block or inline map) and its lower bound."""
    block = re.search(r"^environment:[ \t]*\n((?:[ \t]+.*\n?)*)", pubspec, re.M)
    inline = re.search(r"^environment:[ \t]*\{([^}]*)\}", pubspec, re.M)
    text = block[1] if block else (inline[1] if inline else "")
    sdk = re.search(r"(?:^|[\s,])sdk:\s*['\"]?([^'\"\n,}]+)", text)
    constraint = sdk[1].strip() if sdk else None
    lower = None
    if constraint:
        bound = re.search(r"(?:\^|>=?)\s*(\d+\.\d+\.\d+)", constraint)
        lower = bound[1] if bound else None
    return constraint, lower


def strip(code):
    """Blank comments and string literals, keeping offsets and newlines."""
    out, i, n = list(code), 0, len(code)

    def blank(a, b):
        for k in range(a, min(b, n)):
            if out[k] != "\n":
                out[k] = " "

    while i < n:
        if code.startswith("//", i):
            j = code.find("\n", i)
            j = n if j < 0 else j
            blank(i, j)
            i = j
        elif code.startswith("/*", i):
            depth, j = 0, i
            while j < n:
                if code.startswith("/*", j):
                    depth, j = depth + 1, j + 2
                elif code.startswith("*/", j):
                    depth, j = depth - 1, j + 2
                    if not depth:
                        break
                else:
                    j += 1
            blank(i, j)
            i = j
        elif code[i] in "'\"":
            raw = i > 0 and code[i - 1] in "rR" and not (i > 1 and (code[i - 2].isalnum() or code[i - 2] == "_"))
            quote = code[i:i + 3] if code[i:i + 3] in ("'''", '"""') else code[i]
            j, depth = i + len(quote), 0
            while j < n:
                if not raw and code[j] == "\\":
                    j += 2
                elif depth:
                    depth += {"{": 1, "}": -1}.get(code[j], 0)
                    j += 1
                elif not raw and code.startswith("${", j):
                    depth, j = 1, j + 2
                elif code.startswith(quote, j):
                    j += len(quote)
                    break
                elif len(quote) == 1 and code[j] == "\n":
                    break
                else:
                    j += 1
            blank(i, j)
            i = j
        else:
            i += 1
    return "".join(out)


def bracket_pairs(code):
    """Map each opening bracket offset to its closing one, and back."""
    pairs, stack = {}, []
    for i, c in enumerate(code):
        if c in OPENERS:
            stack.append(i)
        elif c in CLOSERS and stack:
            o = stack.pop()
            pairs[o], pairs[i] = i, o
    return pairs


def skip_back(code, i):
    """Index of the last non-space character before i, after skipping async markers."""
    while True:
        while i > 0 and code[i - 1].isspace():
            i -= 1
        m = re.search(r"\b(?:async\*?|sync\*)$", code[max(0, i - 16):i])
        if not m:
            return i - 1
        i = max(0, i - 16) + m.start()


def word_before(code, i):
    j = skip_back(code, i) + 1
    m = re.search(r"[A-Za-z_$][\w$]*$", code[max(0, j - 200):j])
    return m[0] if m else None


def is_closure(code, pairs, head):
    """head is the offset of a `{` or `=>`: does a function literal start here?"""
    p = skip_back(code, head)
    if p < 0 or code[p] != ")" or p not in pairs:
        return False
    name = word_before(code, pairs[p])
    if name is None or name in {"return", "await", "yield", "else"}:
        return True
    if name in CONTROL:
        return False
    # `foo() {` is a local function; `AsyncData(:final value) =>` is a switch pattern.
    return code[head] == "{" or not name[0].isupper()


def arrow_end(code, pairs, start, limit):
    """End of the expression after `=>` at start: the next , or ; at its depth."""
    i = start + 2
    while i < limit:
        c = code[i]
        if c in OPENERS and i in pairs:
            i = pairs[i] + 1
            continue
        if c in CLOSERS or c in ",;":
            return i
        i += 1
    return limit


def body_after(code, pairs, close_paren, limit):
    """The body region after a parameter list: (start, end) or None."""
    m = re.compile(r"\s*(?:async\*?|sync\*)?\s*(\{|=>)").match(code, close_paren + 1)
    if not m or m.start(1) >= limit:
        return None
    if m[1] == "{":
        return (m.start(1) + 1, pairs.get(m.start(1), limit))
    return (m.end(1), arrow_end(code, pairs, m.start(1), limit))


def direct_reads(code, pairs, start, end):
    """ref.read( offsets in [start, end) that are not inside a nested closure."""
    closures = []
    for m in re.finditer(r"\{|=>", code[start:end]):
        head = start + m.start()
        if is_closure(code, pairs, head):
            stop = pairs.get(head, end) if m[0] == "{" else arrow_end(code, pairs, head, end)
            closures.append((head, stop))
    reads = []
    for m in re.finditer(r"\bref\s*\.\s*read\s*\(", code[start:end]):
        at = start + m.start()
        if not any(a < at < b for a, b in closures):
            reads.append((at, start + m.end() - 1))
    return reads


def class_bodies(code, pairs):
    for m in re.finditer(r"\bclass\s+\w+[^{;]*?\bextends\s+([\w$]+)", code):
        brace = code.find("{", m.end())
        if brace >= 0 and brace in pairs:
            yield m[1], brace, pairs[brace]


def build_methods(code, pairs, open_brace, close_brace):
    """Regions of build() methods declared directly in a class body."""
    for m in re.finditer(r"\bbuild\s*\(", code[open_brace:close_brace]):
        paren = open_brace + m.end() - 1
        enclosing = [o for o in range(open_brace, paren) if code[o] == "{" and pairs.get(o, 0) > paren]
        if enclosing and enclosing[-1] == open_brace and paren in pairs:
            region = body_after(code, pairs, pairs[paren], close_brace)
            if region:
                yield region


def provider_regions(code, pairs):
    """Bodies of provider initializer closures and @riverpod functions."""
    pattern = re.compile(rf"\b{INITIALIZER_PROVIDERS}(?:\s*\.\s*(?:autoDispose|family))*\s*(<[^()]*?>)?\s*\(\s*\(")
    for m in pattern.finditer(code):
        params = m.end() - 1
        if params in pairs:
            region = body_after(code, pairs, pairs[params], len(code))
            if region:
                yield region
    for m in re.finditer(r"@riverpod\b|@Riverpod\s*\(", code):
        at = m.end()
        if m[0].endswith("("):
            at = pairs.get(at - 1, at) + 1
        rest = re.match(r"\s*(?:class\b|[^;{=()]*?\()", code[at:])
        if not rest or rest[0].lstrip().startswith("class"):
            continue
        paren = at + rest.end() - 1
        if paren in pairs:
            region = body_after(code, pairs, pairs[paren], len(code))
            if region:
                yield region


def families_without_autodispose(code, pairs):
    for m in re.finditer(r"\b((?:[A-Z]\w*)?Provider)((?:\s*\.\s*(?:autoDispose|family))+)", code):
        chain = m[2]
        if "family" not in chain or "autoDispose" in chain:
            continue
        rest = re.match(r"\s*(?:<[^()]*?>)?\s*\(", code[m.end():])
        if rest:
            paren = m.end() + rest.end() - 1
            if re.search(r"\bisAutoDispose\s*:\s*true\b", code[paren:pairs.get(paren, paren)]):
                continue
        yield m.start()


def scan_file(code):
    """Findings in one file as (rule, offset) pairs."""
    clean = strip(code)
    pairs = bracket_pairs(clean)
    found = []
    for base, open_brace, close_brace in class_bodies(clean, pairs):
        widget = base in WIDGET_BASES
        if not widget and not NOTIFIER_BASE.match(base):
            continue
        for start, end in build_methods(clean, pairs, open_brace, close_brace):
            for at, paren in direct_reads(clean, pairs, start, end):
                if not widget:
                    found.append(("read-in-provider", at))
                    continue
                argument = clean[paren + 1:pairs.get(paren, paren)]
                notifier = re.search(r"\.\s*notifier\s*$", argument)
                found.append(("read-notifier-in-build" if notifier else "read-in-build", at))
    for start, end in provider_regions(clean, pairs):
        found += [("read-in-provider", at) for at, _ in direct_reads(clean, pairs, start, end)]
    found += [("family-without-autodispose", at) for at in families_without_autodispose(clean, pairs)]
    return clean, sorted(set(found), key=lambda f: f[1])


def scan(project):
    lib = project / "lib"
    style = {"codegen": 0, "manual": 0}
    legacy = {k: 0 for k in ["StateNotifierProvider", "StateProvider", "ChangeNotifierProvider", "legacy_imports", "AutoDispose_or_Family_classes", "typed_ref_parameters"]}
    code_text = []
    findings = []
    files = sorted(p for p in lib.rglob("*.dart") if not p.name.endswith((".g.dart", ".freezed.dart"))) if lib.is_dir() else []
    for path in files:
        code = path.read_text(errors="replace")
        clean, found = scan_file(code)
        code_text.append(clean)
        style["codegen"] += len(re.findall(r"@riverpod\b|@Riverpod\s*\(", clean))
        style["manual"] += len(re.findall(r"(?m)^\s*final\s+\w+\s*=\s*(?:[A-Z]\w*)?Provider\b", clean))
        for name in ["StateNotifierProvider", "StateProvider", "ChangeNotifierProvider"]:
            legacy[name] += len(re.findall(rf"\b{name}\b", clean))
        legacy["legacy_imports"] += len(re.findall(r"(?m)^\s*import\s+['\"]package:\w*riverpod/legacy\.dart['\"]", code))
        legacy["AutoDispose_or_Family_classes"] += len(re.findall(r"\b(?:AutoDispose|Family)[A-Z]\w*", clean))
        legacy["typed_ref_parameters"] += len(re.findall(r"\b(?!Widget)[A-Z]\w*Ref\s+ref\b", clean))
        lines = code.splitlines()
        for rule, at in found:
            line = clean.count("\n", 0, at) + 1
            findings.append({"rule": rule, "file": path.relative_to(project).as_posix(), "line": line, "snippet": lines[line - 1].strip()[:160]})
    kind = ("mixed" if style["manual"] else "codegen") if style["codegen"] else ("manual" if style["manual"] else "none")
    return {"kind": kind, **style}, legacy, findings, "\n".join(code_text)


def lint_setup(project, versions):
    analysis = project / "analysis_options.yaml"
    text = analysis.read_text() if analysis.exists() else ""
    if re.search(r"^plugins:[ \t]*\n(?:[ \t]+.*\n|[ \t]*\n)*?[ \t]+riverpod_lint:", text, re.M):
        return "plugin"
    if versions.get("riverpod_lint") and re.search(r"^\s+-\s*custom_lint\b", text, re.M):
        return "custom_lint"
    return None


def warnings_for(versions, legacy, code, lint, style):
    out = []
    riverpod = versions.get("riverpod")
    if riverpod and version_tuple(riverpod) < (3, 0, 0):
        out.append(f"riverpod {riverpod} is 2.x: read references/migration.md before changing APIs")
    elif riverpod:
        gates = [
            (r"\.listen(?:Manual)?\s*\([^;]*?\bweak\s*:", (3, 2, 0), "`weak:` on WidgetRef.listen/listenManual needs Riverpod 3.2"),
            (r"\ballProviders\s*\(\s*family\s*:", (3, 3, 2), "`container.allProviders(family:)` needs Riverpod 3.3.2"),
            (r"\bProviderDisposedException\b", (3, 5, 0), "`ProviderDisposedException` from .future needs Riverpod 3.5"),
        ]
        for pattern, minimum, message in gates:
            if version_tuple(riverpod) < minimum and re.search(pattern, code, re.S):
                out.append(f"{message}, but {riverpod} is resolved: use the fallback in the skill's references or upgrade")
    for package in ("riverpod_generator", "riverpod_annotation"):
        v = versions.get(package)
        if v and "-" in v.split("+")[0]:
            out.append(f"{package} {v} is a prerelease: pin the version from SKILL.md's version table for this Dart SDK")
    if style["codegen"] and not versions.get("riverpod_generator"):
        out.append("@riverpod annotations found but riverpod_generator isn't resolved: add it and build_runner to dev_dependencies")
    if any(legacy.values()):
        out.append("legacy (pre-3.0) APIs found: see references/migration.md before extending them")
    if riverpod and not lint:
        out.append("riverpod_lint isn't enabled: consider adding it (references/flutter-and-hooks.md); it doesn't cover the findings above")
    return out


def main():
    parser = argparse.ArgumentParser(
        description="Report a project's Riverpod setup and likely rule breaks as JSON, for the riverpod skill's Step 1. Read-only.",
        epilog="Exit codes: 0 report printed, 2 no pubspec.yaml, 3 no pubspec.lock (run pub get first). "
        "build() findings are heuristics: helper methods taking a WidgetRef and Consumer(builder:) closures are not followed.",
    )
    parser.add_argument("--project", default=".", help="project directory containing pubspec.yaml (default: .)")
    args = parser.parse_args()

    project = Path(args.project).resolve()
    pubspec_path = project / "pubspec.yaml"
    if not pubspec_path.exists():
        print(f"error: no pubspec.yaml in {project}; pass --project with the package directory", file=sys.stderr)
        return 2
    pubspec = pubspec_path.read_text()
    lock = find_lock(project, pubspec)
    if not lock:
        print("error: no pubspec.lock found; run `flutter pub get` (or `dart pub get`) first", file=sys.stderr)
        return 3

    packages = read_lock(lock.read_text())
    versions = {p: packages.get(p, {}).get("version") for p in PACKAGES}
    constraint, lower = sdk_constraint(pubspec)
    style, legacy, findings, code = scan(project)
    lint = lint_setup(project, versions)
    report = {
        "versions": versions,
        "sdk": {"constraint": constraint, "lower_bound": lower},
        "style": style,
        "legacy": legacy,
        "riverpod_lint": lint,
        "findings": findings[:MAX_FINDINGS],
        "findings_total": len(findings),
        "warnings": warnings_for(versions, legacy, code, lint, style),
    }
    json.dump(report, sys.stdout, indent=2)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
