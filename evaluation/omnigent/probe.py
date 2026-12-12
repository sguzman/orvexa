"""Offline configuration parser probe, never start an agent."""
from importlib.metadata import version
from pathlib import Path
from omnigent.spec import load

assert version("omnigent") == "0.25.0"
assert version("omnigent-client") == "0.25.0"
assert version("omnigent-ui-sdk") == "0.25.0"
spec = load(Path(__file__).parent / "fixture")
assert spec.name == "orvexa-parser-probe"
assert spec.spec_version == 1
print("Omnigent pinned package imports and native YAML parser passed")
