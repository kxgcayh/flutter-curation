"""Check skills/riverpod/scripts/inspect_project.py (run by validate.json "commands").

1. On this fixture, after `flutter pub get`: the reported versions match
   pubspec.lock and the SDK lower bound and style are read.
2. The lib/inspect/ cases (compiled and analyzed with the fixture): every line
   marked `// expect: <rule>` is reported with that rule, and nothing else is.
3. On small synthetic projects in a temp dir: exit codes, a pub workspace
   lock, each warning, legacy counts, riverpod_lint detection and the cap.
Exits non-zero with the failed checks listed.
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SCRIPT = ROOT.parents[2] / "skills" / "riverpod" / "scripts" / "inspect_project.py"
CASES = ROOT / "lib" / "inspect"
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
    return (json.loads(r.stdout) if r.returncode == 0 else None), r.stderr


def lock_entry(name, version, dependency="direct main"):
    return f'  {name}:\n    dependency: "{dependency}"\n    description:\n      name: {name}\n      sha256: "0"\n      url: "https://pub.dev"\n    source: hosted\n    version: "{version}"\n'


def make(base, name, packages, files=None, lock=True, extra=""):
    project = base / name
    (project / "lib").mkdir(parents=True)
    (project / "pubspec.yaml").write_text(f"name: {name}\nenvironment:\n  sdk: ^3.8.0\n{extra}")
    if lock:
        (project / "pubspec.lock").write_text("packages:\n" + "".join(lock_entry(n, v) for n, v in packages.items()) + 'sdks:\n  dart: ">=3.8.0 <4.0.0"\n')
    for path, text in (files or {}).items():
        (project / path).parent.mkdir(parents=True, exist_ok=True)
        (project / path).write_text(text)
    return project


def fixture():
    lock = (ROOT / "pubspec.lock").read_text()
    report, _ = run(ROOT)
    for package in ["riverpod", "flutter_riverpod", "hooks_riverpod", "riverpod_annotation", "riverpod_generator", "flutter_hooks"]:
        m = re.search(rf"\n  {package}:\n(?:    .*\n)*?    version: \"([^\"]+)\"", lock)
        check(report["versions"][package] == (m[1] if m else None), f"fixture: {package} version {report['versions'][package]} != lock {m and m[1]}")
    check(report["sdk"]["lower_bound"] == "3.8.0", f"fixture: sdk lower bound {report['sdk']}")
    check(report["style"]["kind"] == "mixed", f"fixture: style {report['style']}")


def cases(base):
    """Copy lib/inspect/ into a project of its own so the cap can't hide a case."""
    project = make(base, "cases", {"riverpod": "3.5.0"})
    expected = set()
    for path in sorted(CASES.glob("*.dart")):
        if path.name.endswith(".g.dart"):
            continue
        shutil.copy(path, project / "lib" / path.name)
        for number, line in enumerate(path.read_text().splitlines(), 1):
            m = re.search(r"// expect: ([a-z-]+)\s*$", line)
            if m:
                expected.add((f"lib/{path.name}", number, m[1]))
    # Generated files are skipped even when they break a rule.
    (project / "lib" / "widgets.g.dart").write_text((CASES / "widgets.dart").read_text())
    report, _ = run(project)
    got = {(f["file"], f["line"], f["rule"]) for f in report["findings"]}
    check(len(expected) >= 10, f"cases: only {len(expected)} expect markers found in {CASES}")
    check(report["findings_total"] == len(report["findings"]), f"cases: capped at {len(report['findings'])} of {report['findings_total']}")
    for missing in sorted(expected - got):
        check(False, f"cases: not reported {missing}")
    for extra in sorted(got - expected):
        check(False, f"cases: unexpected finding {extra}")


def synthetic(base):
    p = make(base, "nolock", {}, lock=False)
    _, err = run(p, expect=3)
    check("pub get" in err, f"no lock: stderr {err!r}")
    run(base, expect=2)

    ws = make(base, "ws", {"riverpod": "3.3.2", "flutter_riverpod": "3.3.2"}, extra="workspace: [app]\n")
    member = ws / "app"
    (member / "lib").mkdir(parents=True)
    (member / "pubspec.yaml").write_text("name: app\nenvironment:\n  sdk: ^3.8.0\nresolution: workspace\n")
    report, _ = run(member)
    check(report["versions"]["flutter_riverpod"] == "3.3.2", f"workspace lock: {report['versions']}")

    widget = "void f(WidgetRef ref) {\n  ref.listen(p, (a, b) {}, weak: true);\n}\n"
    for version, warned in (("3.1.0", True), ("3.2.0", False)):
        report, _ = run(make(base, f"weak_{version}", {"riverpod": version}, {"lib/a.dart": widget}))
        check(any("`weak:`" in w for w in report["warnings"]) == warned, f"weak: on riverpod {version}: {report['warnings']}")
    for version, warned in (("3.4.3", True), ("3.5.0", False)):
        report, _ = run(make(base, f"disposed_{version}", {"riverpod": version}, {"lib/a.dart": "void f(Object e) => e is ProviderDisposedException;\n"}))
        check(any("ProviderDisposedException" in w for w in report["warnings"]) == warned, f"ProviderDisposedException on riverpod {version}: {report['warnings']}")
    report, _ = run(make(base, "comment_only", {"riverpod": "3.1.0"}, {"lib/a.dart": "// ref.listen(p, (a, b) {}, weak: true);\n"}))
    check(not any("`weak:`" in w for w in report["warnings"]), f"weak: in a comment: {report['warnings']}")

    legacy = ("import 'package:flutter_riverpod/legacy.dart';\n"
              "final a = StateNotifierProvider<C, int>((ref) => C());\n"
              "final b = StateProvider<int>((ref) => 0);\n"
              "class N extends AutoDisposeNotifier<int> {}\n"
              "@riverpod\nint value(ValueRef ref) => 0;\n")
    report, _ = run(make(base, "legacy", {"riverpod": "2.6.1", "riverpod_generator": "2.6.5"}, {"lib/a.dart": legacy}))
    want = {"StateNotifierProvider": 1, "StateProvider": 1, "ChangeNotifierProvider": 0, "legacy_imports": 1, "AutoDispose_or_Family_classes": 1, "typed_ref_parameters": 1}
    check(report["legacy"] == want, f"legacy counts: {report['legacy']}")
    w = " | ".join(report["warnings"])
    check("is 2.x" in w and "legacy (pre-3.0)" in w, f"riverpod 2.x: {report['warnings']}")
    check(report["style"] == {"kind": "mixed", "codegen": 1, "manual": 2}, f"legacy style: {report['style']}")

    report, _ = run(make(base, "pre", {"riverpod": "3.5.0", "riverpod_generator": "4.0.0-dev.3"}, {"lib/a.dart": "@riverpod\nint v(Ref ref) => 0;\n"}))
    check(any("prerelease" in w for w in report["warnings"]), f"prerelease generator: {report['warnings']}")
    check(report["style"]["kind"] == "codegen", f"codegen style: {report['style']}")
    report, _ = run(make(base, "nogen", {"riverpod": "3.5.0"}, {"lib/a.dart": "@Riverpod(keepAlive: true)\nint v(Ref ref) => 0;\n"}))
    check(any("riverpod_generator isn't resolved" in w for w in report["warnings"]), f"@Riverpod without generator: {report['warnings']}")

    report, _ = run(make(base, "custom_lint", {"riverpod": "3.0.3", "riverpod_lint": "3.0.3", "custom_lint": "0.8.0"},
                         {"analysis_options.yaml": "analyzer:\n  plugins:\n    - custom_lint\n"}))
    check(report["riverpod_lint"] == "custom_lint", f"custom_lint setup: {report['riverpod_lint']}")

    many = "".join(f"final p{i} = Provider.family<int, int>((ref, id) => id);\n" for i in range(60))
    report, _ = run(make(base, "cap", {"riverpod": "3.5.0"}, {"lib/a.dart": many}))
    check(len(report["findings"]) == 50 and report["findings_total"] == 60, f"cap: {len(report['findings'])} of {report['findings_total']}")

    clean = ("final p = Provider.autoDispose.family<int, int>((ref, id) => id);\n"
             "class W extends ConsumerWidget {\n  Widget build(BuildContext context, WidgetRef ref) {\n"
             "    // ref.read(p(1)) in a comment\n    final text = 'ref.read(p(1))';\n"
             "    return Text(text, key: ValueKey(ref.watch(p(1))));\n  }\n}\n")
    report, _ = run(make(base, "clean", {"riverpod": "3.5.0", "flutter_riverpod": "3.5.0"},
                         {"lib/a.dart": clean, "analysis_options.yaml": "plugins:\n  riverpod_lint: 3.2.0\n"}))
    check(report["riverpod_lint"] == "plugin", f"plugin setup: {report['riverpod_lint']}")
    check(report["warnings"] == [] and report["findings"] == [], f"clean project: {report['warnings']} {report['findings']}")
    check(report["style"] == {"kind": "manual", "codegen": 0, "manual": 1}, f"manual style: {report['style']}")


def main():
    try:
        fixture()
        with tempfile.TemporaryDirectory() as tmp:
            cases(Path(tmp))
            synthetic(Path(tmp))
    except Stop:
        pass
    for f in failures:
        print(f"FAIL {f}")
    print(f"inspect_project.py: {'FAILED' if failures else 'ok'} ({len(failures)} failures)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
