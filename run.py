"""Generate onboarding docs from a chat-workspace export.

Usage: python run.py <export_dir> [--out out]

Everything runs locally except one LLM call per artifact, which receives
only pseudonymized channel summaries. Outputs are drafts for human review.
"""

import argparse
import sys

from pipeline.export import write_artifacts
from pipeline.generate import generate_artifacts
from pipeline.parsers import discord


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export_dir", help="Directory containing a DiscordChatExporter JSON export")
    parser.add_argument("--out", default="out", help="Output directory (default: out)")
    parser.add_argument("--viewer", default="viewer/public/data", help="Viewer data dir to copy artifacts into ('' to skip)")
    args = parser.parse_args()

    print(f"Parsing export: {args.export_dir}")
    workspace, anonymizer = discord.parse_export(args.export_dir)
    print(f"  {workspace.channel_count} channels, categories: {', '.join(workspace.categories)}")

    print("Generating manifest + norms guide (2 LLM calls)...")
    manifest, norms = generate_artifacts(workspace, anonymizer.known_names)

    written = write_artifacts(manifest, norms, args.out, args.viewer or None)
    for path in written:
        print(f"  wrote {path}")
    print("Done. These are drafts: review before using for onboarding.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
