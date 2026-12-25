"""Print what Home Assistant's own integrations need, for those that ours depends on."""

import json
from pathlib import Path

import homeassistant

COMPONENTS = Path(homeassistant.__file__).parent / "components"
seen, queue = set(), json.loads(Path("custom_components/horisont/manifest.json").read_text())["dependencies"]
while queue:
    name = queue.pop()
    if name in seen:
        continue
    seen.add(name)
    manifest = json.loads((COMPONENTS / name / "manifest.json").read_text())
    queue += manifest.get("dependencies", [])
    print(*manifest.get("requirements", []), sep="\n")
