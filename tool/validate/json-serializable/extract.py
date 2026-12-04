"""Write the skill's Dart libraries into the code generation fixture."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SKILL = ROOT.parents[2] / "skills" / "json-serializable"
FENCE = re.compile(r"^```dart\s*\n(.*?)^```\s*$", re.M | re.S)
PART = re.compile(r"(?m)^part '[^']+\.g\.dart';$")


def main():
    lib = ROOT / "lib"
    lib.mkdir(exist_ok=True)
    for old in lib.glob("*__*.dart"):
        old.unlink()

    rows = []
    for source in sorted(SKILL.rglob("*.md")):
        text = source.read_text()
        for number, match in enumerate(FENCE.finditer(text), 1):
            name = f"{source.stem}__{number}"
            location = f"{source.relative_to(SKILL)}:{text.count(chr(10), 0, match.start()) + 1}"
            code, count = PART.subn(f"part '{name}.g.dart';", match[1])
            if count != 1:
                raise SystemExit(f"{location}: expected one generated part directive")
            (lib / f"{name}.dart").write_text(f"// Extracted from {location}\n{code}")
            rows.append({"fixture": f"lib/{name}.dart", "source": location})

    (ROOT / "manifest.json").write_text(json.dumps(rows, indent=2) + "\n")
    print(f"Extracted {len(rows)} Dart fixtures.")


if __name__ == "__main__":
    main()
