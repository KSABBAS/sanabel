"""Print the licence each Kaggle source declares (needs the Kaggle CLI, already signed in)."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from sanabel.jobs.data_audit import DEFAULT_SOURCES, NEW_SOURCES_V2  # noqa: E402

for source in DEFAULT_SOURCES + NEW_SOURCES_V2:
    if source.get("kind") != "dataset":
        continue
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["kaggle", "datasets", "metadata", source["ref"], "-p", tmp], capture_output=True, text=True)
        files = list(Path(tmp).glob("*.json"))
        if not files:
            print(f"{source['id']:4s} {source['ref']}: no metadata")
            continue
        meta = json.loads(files[0].read_text(encoding="utf-8"))
        meta = meta.get("info", meta)
        print(f"{source['id']:4s} {source['ref']:70s} {[lic.get('name') for lic in meta.get('licenses', [])]}")
