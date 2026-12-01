"""Check skills/freezed/scripts/inspect_project.py (run by validate.json "commands").

1. On this fixture, after `flutter pub get`: the reported versions and
   dependency kinds match pubspec.lock, and lib/ models are counted.
2. On small synthetic projects in a temp dir: exit codes, a pub workspace
   lock above the package, each warning, and the build.yaml / freezed_lint
   detection.
Exits non-zero with the failed checks listed.
"""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SCRIPT = ROOT.parents[2] / "skills" / "freezed" / "scripts" / "inspect_project.py"
failures = []


def check(ok, message):
    if not ok:
        failures.append(message)


class Stop(Exception):
    pass


def run(project, expect=0):
    """Run inspect_project.py; a report is required when exit 0 is expected."""
    r = subprocess.run([sys.executable, str(SCRIPT), "--project", str(project)], capture_output=True, text=True)
    if r.returncode != expect:
        failures.append(f"{project.name}: exit {r.returncode} (expected {expect})\n{r.stderr[-2000:]}")
        raise Stop
    return r.returncode, (json.loads(r.stdout) if r.returncode == 0 else None), r.stderr


def lock_entry(name, version, dependency):
    return f'  {name}:\n    dependency: "{dependency}"\n    description:\n      name: {name}\n      sha256: "0"\n      url: "https://pub.dev"\n    source: hosted\n    version: "{version}"\n'


def make(base, name, sdk, entries, files=None, lock=True):
    project = base / name
    (project / "lib").mkdir(parents=True)
    (project / "pubspec.yaml").write_text(f"name: {name}\nenvironment:\n  sdk: '{sdk}'\n")
    if lock:
        (project / "pubspec.lock").write_text("packages:\n" + "".join(lock_entry(*e) for e in entries) + 'sdks:\n  dart: ">=3.8.0 <4.0.0"\n')
    for path, text in (files or {}).items():
        (project / path).parent.mkdir(parents=True, exist_ok=True)
        (project / path).write_text(text)
    return project


def fixture():
    lock = (ROOT / "pubspec.lock").read_text()
    _, report, _ = run(ROOT)
    for package in ["freezed", "freezed_annotation", "json_serializable", "json_annotation", "build_runner"]:
        m = re.search(rf"\n  {package}:\n(?:    .*\n)*?    version: \"([^\"]+)\"", lock)
        check(report["versions"][package] == (m[1] if m else None), f"fixture: {package} version {report['versions'][package]} != lock {m and m[1]}")
    check(report["dependencies"]["freezed"] == "dev", "fixture: freezed should be a dev dependency")
    check(report["dependencies"]["freezed_annotation"] == "main", "fixture: freezed_annotation should be a main dependency")
    check(report["code"]["freezed_classes"] > 0, "fixture: no @freezed classes counted in lib/")
    check(report["code"]["from_json"] > 0, "fixture: no fromJson factories counted in lib/")
    check(report["sdk"]["lower_bound"] == "3.8.0", f"fixture: sdk lower bound {report['sdk']['lower_bound']}")


def synthetic(base):
    p = make(base, "nolock", ">=3.8.0 <4.0.0", [], lock=False)
    _, _, err = run(p, expect=3)
    check("pub get" in err, f"no lock: stderr {err!r}")

    run(base, expect=2)

    ws = make(base, "ws", "^3.8.0", [("freezed", "3.2.5", "transitive")])
    member = ws / "packages" / "app"
    (member / "lib").mkdir(parents=True)
    (member / "pubspec.yaml").write_text("name: app\nenvironment:\n  sdk: ^3.8.0\nresolution: workspace\n")
    _, report, _ = run(member)
    check(report["versions"]["freezed"] == "3.2.5", f"workspace lock: {report['versions']}")

    p = make(base, "pre", ">=3.8.0 <4.0.0", [
        ("freezed", "4.0.0-dev.3", "direct dev"),
        ("freezed_annotation", "3.1.0", "direct main"),
        ("json_serializable", "6.15.2", "direct dev"),
        ("json_annotation", "4.9.0", "direct main"),
    ], {"lib/a.dart": "@freezed\nabstract class A with _$A {\n  factory A.fromJson(Map<String, dynamic> json) => _$AFromJson(json);\n}\nvoid f(A a) => a.when();\n",
        "lib/a.freezed.dart": "@freezed @freezed .when( .when(\n"})
    _, report, _ = run(p)
    w = " | ".join(report["warnings"])
    check("prerelease" in w, "prerelease freezed: no warning")
    check("below 3.13" in w, "freezed 4 with sdk lower bound 3.8: no primary-constructor warning")
    check("invalid_annotation_target" in w, "json_annotation 4.9.0: no invalid_annotation_target warning")
    check("legacy when/map" in w, "a.when(: no legacy warning")
    check(report["code"]["freezed_classes"] == 1 and report["code"][".when("] == 1, f"generated files must be skipped: {report['code']}")

    p = make(base, "wrongdeps", "^3.8.0", [
        ("freezed", "3.2.5", "direct main"),
        ("freezed_annotation", "3.1.0", "direct dev"),
        ("json_annotation", "4.12.0", "direct main"),
    ], {"lib/a.dart": "factory A.fromJson(Map<String, dynamic> json) => _$AFromJson(json);\n"})
    _, report, _ = run(p)
    w = " | ".join(report["warnings"])
    check("freezed is in dependencies" in w, "freezed in main deps: no warning")
    check("freezed_annotation is in dev_dependencies" in w, "freezed_annotation in dev deps: no warning")
    check("json_serializable isn't resolved" in w, "fromJson without json_serializable: no warning")
    check("invalid_annotation_target" not in w, "json_annotation 4.12.0 without json_serializable: unexpected warning")

    p = make(base, "clean", "^3.13.0", [
        ("freezed", "4.0.3", "direct dev"),
        ("freezed_annotation", "3.1.0", "direct main"),
        ("json_serializable", "6.15.2", "direct dev"),
        ("json_annotation", "4.12.0", "direct main"),
    ], {"build.yaml": "targets:\n  $default:\n    builders:\n      freezed:\n        options:\n          map: false\n",
        "analysis_options.yaml": "plugins:\n  freezed_lint: ^0.1.0\n"})
    _, report, _ = run(p)
    check(report["warnings"] == [], f"clean freezed 4 project: unexpected warnings {report['warnings']}")
    check(report["config"] == {"build_yaml_freezed": True, "freezed_lint_plugin": True}, f"config detection: {report['config']}")

    p = make(base, "none", "^3.8.0", [("collection", "1.19.0", "direct main")], {"lib/a.dart": "@freezed\nabstract class A {}\n"})
    _, report, _ = run(p)
    check(any("freezed isn't resolved" in w for w in report["warnings"]), "@freezed without freezed: no warning")


def main():
    try:
        fixture()
        with tempfile.TemporaryDirectory() as tmp:
            synthetic(Path(tmp))
    except Stop:
        pass
    for f in failures:
        print(f"FAIL {f}")
    print(f"inspect_project.py: {'FAILED' if failures else 'ok'} ({len(failures)} failures)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
