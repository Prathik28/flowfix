"""The few facts about a design that rules and the guard need."""
import json
import re
from pathlib import Path


class Design:
    def __init__(self, directory, config=None):
        self.dir = Path(directory).resolve()
        self.config_path = self.dir / "config.json"
        self.config = config if config is not None else json.loads(self.config_path.read_text())
        files = self.config.get("VERILOG_FILES", [])
        self.sources = []
        for entry in [files] if isinstance(files, str) else files:
            pattern = entry.replace("dir::", "")
            self.sources += sorted(self.dir.glob(pattern))
        text = "\n".join(p.read_text(errors="replace") for p in self.sources)
        self.text = re.sub(r"//[^\n]*|/\*.*?\*/", "", text, flags=re.S)

    def modules(self):
        return re.findall(r"\bmodule\s+(\w+)", self.text)

    def inputs(self):
        return re.findall(r"\binput\b(?:\s+(?:wire|reg|logic|signed))*\s*(?:\[[^\]]*\])?\s*(\w+)",
                          self.text)

    def clocks(self):
        """Inputs used as a clock edge, leaving out resets."""
        edges = re.findall(r"posedge\s+(\w+)", self.text)
        inputs = set(self.inputs())
        return sorted({e for e in edges if e in inputs and not re.search(r"rst|reset", e, re.I)})
