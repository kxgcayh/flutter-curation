#!/usr/bin/env python3
"""Report a project's freezed setup as JSON (read-only, Python 3 stdlib only).

Run from the Dart or Flutter project root, or pass --project DIR. Prints one
JSON object to stdout:

  versions      resolved versions from pubspec.lock (null if not resolved)
  dependencies  "main" / "dev" / "transitive" for each package (null if absent)
  sdk           the pubspec.yaml environment sdk constraint and its lower bound
  code          counts in lib/ (generated *.freezed.dart / *.g.dart excluded)
  config        build.yaml has a freezed section; freezed_lint plugin enabled
  warnings      rules from the freezed skill that apply to this project

`.map(` calls are not counted: they can't be told apart from Iterable.map.

Exit codes: 0 report printed; 2 no pubspec.yaml in the project directory;
3 no pubspec.lock found (run `flutter pub get` or `dart pub get` first).
"""
import argparse
import json
import re
import sys
from pathlib import Path

PACKAGES = ["freezed", "freezed_annotation", "json_serializable", "json_annotation", "build_runner", "freezed_lint"]
LEGACY_CALLS = ["when", "maybeWhen", "whenOrNull", "maybeMap", "mapOrNull"]
WORKSPACE_RESOLUTION = re.compile(r"^resolution:[ \t]*(?:workspace|'workspace'|\"workspace\")[ \t]*(?:#[^\n]*)?$", re.M)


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


def declared(pubspec):
    """Package names under the top-level dependencies / dev_dependencies keys."""
    sections = {}
    for key, kind_name in (("dependencies", "main"), ("dev_dependencies", "dev")):
        m = re.search(rf"^{key}:[ \t]*\n((?:(?:[ \t]+.*|[ \t]*)\n?)*)", pubspec, re.M)
        if m:
            entries = re.findall(r"^([ \t]+)([a-z0-9_]+):", m[1], re.M)
            for indent, name in entries:
                if indent == entries[0][0]:
                    sections.setdefault(name, kind_name)
    return sections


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


def kind(name, packages, sections):
    """main / dev from this package's own pubspec.yaml (a workspace lock
    merges every member's dependencies); transitive if only in the lock."""
    if name in sections:
        return sections[name]
    return "transitive" if name in packages else None


def sdk_constraint(pubspec):
    """The environment sdk constraint (block or inline map) and its lower
    bound; `>3.8.0` gives 3.8.0, which sets the same language version."""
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


def scan(lib):
    counts = {"freezed_classes": 0, "unfreezed_classes": 0, "from_json": 0, **{f".{c}(": 0 for c in LEGACY_CALLS}}
    if not lib.is_dir():
        return counts
    for path in lib.rglob("*.dart"):
        if path.name.endswith((".freezed.dart", ".g.dart")):
            continue
        code = path.read_text(errors="replace")
        counts["freezed_classes"] += len(re.findall(r"@(?:freezed|Freezed\()", code))
        counts["unfreezed_classes"] += len(re.findall(r"@unfreezed\b", code))
        counts["from_json"] += len(re.findall(r"=>\s*_\$\w+FromJson\(", code))
        for call in LEGACY_CALLS:
            counts[f".{call}("] += len(re.findall(rf"\.{call}\(", code))
    return counts


def warnings_for(versions, deps, lower, code):
    out = []
    freezed = versions.get("freezed")
    if freezed:
        if version_tuple(freezed)[0] < 3:
            out.append("freezed 2.x: models need migrating to 3.x (abstract/sealed classes); see references/configuration-and-migration.md")
        if "-" in freezed.split("+")[0]:
            out.append(f"freezed {freezed} is a prerelease; on Flutter 3.44 or older use `freezed: ^3.2.0`")
        if version_tuple(freezed)[0] >= 4 and lower and version_tuple(lower) < (3, 13, 0):
            out.append(f"freezed 4 resolved, but the sdk lower bound {lower} sets a language version below 3.13: primary-constructor classes won't compile")
    elif code["freezed_classes"] or code["unfreezed_classes"]:
        out.append("@freezed classes found but freezed isn't resolved: add freezed and build_runner to dev_dependencies")
    if deps.get("freezed") == "main":
        out.append("freezed is in dependencies: move it to dev_dependencies (freezed_annotation stays in dependencies)")
    if deps.get("freezed_annotation") == "dev":
        out.append("freezed_annotation is in dev_dependencies: move it to dependencies")
    if code["from_json"] and not versions.get("json_serializable"):
        out.append("fromJson factories found but json_serializable isn't resolved: add it to dev_dependencies")
    ja = versions.get("json_annotation")
    if ja and versions.get("json_serializable") and version_tuple(ja) < (4, 10, 0):
        out.append(f"json_annotation {ja} < 4.10: @JsonKey on constructor parameters warns invalid_annotation_target")
    if sum(code[f".{c}("] for c in LEGACY_CALLS):
        if freezed and version_tuple(freezed)[:2] == (3, 0):
            out.append(f"legacy when/map calls found, but freezed {freezed} doesn't generate them (3.0 removed them, 3.1 brought them back): use switch or upgrade to ^3.1.0")
        else:
            out.append("legacy when/map calls found: generated by freezed 3.1+ unless turned off; prefer switch for new code (see references/unions.md)")
    return out


def main():
    parser = argparse.ArgumentParser(
        description="Report a project's freezed setup as JSON, for the freezed skill's Step 1. Read-only.",
        epilog="Exit codes: 0 report printed, 2 no pubspec.yaml, 3 no pubspec.lock (run pub get first).",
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
    sections = declared(pubspec)
    versions = {p: packages.get(p, {}).get("version") for p in PACKAGES}
    deps = {p: kind(p, packages, sections) for p in PACKAGES}
    constraint, lower = sdk_constraint(pubspec)
    code = scan(project / "lib")
    build_yaml = project / "build.yaml"
    analysis = project / "analysis_options.yaml"
    config = {
        "build_yaml_freezed": bool(build_yaml.exists() and re.search(r"^\s+freezed(?::freezed)?:\s*$", build_yaml.read_text(), re.M)),
        "freezed_lint_plugin": bool(analysis.exists() and re.search(r"^plugins:\s*\n(?:[ \t]+.*\n)*?[ \t]+freezed_lint:", analysis.read_text(), re.M)),
    }
    report = {
        "versions": versions,
        "dependencies": deps,
        "sdk": {"constraint": constraint, "lower_bound": lower},
        "code": code,
        "config": config,
        "warnings": warnings_for(versions, deps, lower, code),
    }
    json.dump(report, sys.stdout, indent=2)
    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
