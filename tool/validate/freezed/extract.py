"""Turn every ```dart block of skills/freezed into a library under lib/.

Each block is a whole library (imports, `part` lines, models and code using
them). Its `part 'x.freezed.dart'` / `part 'x.g.dart'` lines are renamed to
match the fixture file, so build_runner generates them. validate.json
"needs_version" skips a block when the resolved package (or `dart`, the SDK
on PATH) is older than "min", e.g. Dart 3.13 primary constructors; a block
gated on `dart` gets a `// @dart=<min>` override, since the fixture's SDK
lower bound sets an older language version. "ignore_below" adds analyzer
codes to one block's ignore line while a package is older than "min".
"""
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SKILL = ROOT.parents[2] / "skills" / "freezed"
FENCE = re.compile(r"^```dart\s*\n(.*?)^```\s*$", re.M | re.S)
HEADER = "// ignore_for_file: unused_element, unused_local_variable, avoid_print, deprecated_member_use_from_same_package"


def version_tuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", v.split("+")[0].split("-")[0])[:3])


def resolved(package):
    if package == "dart":
        out = subprocess.run(["dart", "--version"], capture_output=True, text=True)
        m = re.search(r"Dart SDK version: (\S+)", out.stdout + out.stderr)
        return m.group(1) if m else None
    lock = ROOT / "pubspec.lock"
    if not lock.exists():
        return None
    m = re.search(rf"\n  {re.escape(package)}:\n(?:    .*\n)*?    version: \"([^\"]+)\"", lock.read_text())
    return m.group(1) if m else None


def main():
    config = json.loads((ROOT / "validate.json").read_text())
    lib = ROOT / "lib"
    lib.mkdir(exist_ok=True)
    for old in lib.glob("*__*.dart"):
        old.unlink()
    rows, written = [], 0
    for source in sorted(SKILL.rglob("*.md")):
        text = source.read_text()
        for n, m in enumerate(FENCE.finditer(text), 1):
            name = f"{source.stem}__{n}"
            rel = f"{source.relative_to(SKILL)}:{text.count(chr(10), 0, m.start()) + 1}"
            need = config.get("needs_version", {}).get(name)
            have = need and resolved(need["package"])
            if need and (not have or version_tuple(have) < version_tuple(need["min"])):
                rows.append({"fixture": name, "source": rel, "skipped": f"{need['reason']} (resolved {need['package']} {have})"})
                continue
            code = m[1]
            if "part '" not in code or "package:freezed_annotation/" not in code:
                raise SystemExit(f"{rel}: {name} must be a whole library (import + part lines)")
            header = HEADER
            ignore = config.get("ignore_below", {}).get(name)
            if ignore:
                have_ignore = resolved(ignore["package"])
                if have_ignore and version_tuple(have_ignore) < version_tuple(ignore["min"]):
                    header += ", " + ", ".join(ignore["codes"])
            if need and need["package"] == "dart":
                header = "// @dart=" + ".".join(need["min"].split(".")[:2]) + "\n" + header
            code = re.sub(r"part '[^']+\.freezed\.dart';", f"part '{name}.freezed.dart';", code)
            code = re.sub(r"part '[^']+\.g\.dart';", f"part '{name}.g.dart';", code)
            (lib / f"{name}.dart").write_text(f"{header}\n// Extracted from {rel}\n{code}")
            rows.append({"fixture": f"lib/{name}.dart", "source": rel})
            written += 1
    (ROOT / "manifest.json").write_text(json.dumps(rows, indent=2) + "\n")
    print(f"Extracted {len(rows)} fences into {written} fixtures ({len(rows) - written} skipped).")


if __name__ == "__main__":
    main()
