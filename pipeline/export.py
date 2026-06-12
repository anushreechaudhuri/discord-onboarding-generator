"""Write artifacts: JSON + CSV manifest (Sheets/Airtable-friendly) and a
markdown norms guide. Also copies everything into the viewer's public dir."""

import csv
import json
import shutil
from pathlib import Path

from pipeline.models import ChannelsManifest, NormsGuide

CSV_COLUMNS = ["name", "category", "purpose", "activity", "recommendation", "evidence", "confidence"]


def write_artifacts(manifest: ChannelsManifest, norms: NormsGuide, out_dir: str | Path, viewer_public: str | Path | None = None) -> list[Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    manifest_json = out / "manifest.json"
    manifest_json.write_text(json.dumps(manifest.model_dump(mode="json"), indent=2))

    manifest_csv = out / "manifest.csv"
    with manifest_csv.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for entry in manifest.entries:
            row = entry.model_dump(mode="json")
            writer.writerow({k: row.get(k, "") for k in CSV_COLUMNS})

    norms_md = out / "norms_guide.md"
    norms_md.write_text(render_norms(norms))

    written = [manifest_json, manifest_csv, norms_md]

    if viewer_public:
        dest = Path(viewer_public)
        dest.mkdir(parents=True, exist_ok=True)
        for path in written:
            shutil.copy(path, dest / path.name)

    return written


def render_norms(norms: NormsGuide) -> str:
    lines = [f"# {norms.title}", "", norms.intro, ""]
    for section in norms.sections:
        lines.append(f"## {section.heading}")
        lines.extend(f"- {b}" for b in section.bullets)
        lines.append("")
    lines.append("## What this draft can't tell you")
    lines.extend(f"- {item}" for item in norms.limitations)
    lines.append("")
    return "\n".join(lines)
