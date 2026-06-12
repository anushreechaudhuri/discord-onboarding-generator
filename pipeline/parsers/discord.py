"""Parser for DiscordChatExporter JSON exports.

One JSON file per channel, each with guild/channel metadata and a messages
array. A Slack export parser would live alongside this module and produce
the same WorkspaceSummary (Slack exports are one folder per channel with
daily JSON files; user IDs resolve via users.json).
"""

import json
from collections import Counter
from pathlib import Path

from pipeline.anonymize import Anonymizer
from pipeline.models import (
    ChannelStats,
    ChannelSummary,
    MessageSample,
    WorkspaceSummary,
)

MAX_SAMPLES_PER_CHANNEL = 30
MAX_CONTENT_CHARS = 280


def parse_export(export_dir: str | Path) -> tuple[WorkspaceSummary, Anonymizer]:
    export_dir = Path(export_dir)
    files = sorted(export_dir.glob("*.json"))
    if not files:
        raise FileNotFoundError(f"No channel JSON files found in {export_dir}")

    raw = [json.loads(f.read_text()) for f in files]

    # First pass: register every author and mention so scrubbing covers
    # names that appear in text before that person's own messages.
    anonymizer = Anonymizer()
    for data in raw:
        for m in data.get("messages", []):
            anonymizer.register_person(m["author"])
            for mention in m.get("mentions", []):
                anonymizer.register_person(mention)

    channels: list[ChannelSummary] = []
    workspace_name = "workspace"
    for data in raw:
        workspace_name = data.get("guild", {}).get("name", workspace_name)
        channels.append(_parse_channel(data, anonymizer))

    categories = sorted({c.category for c in channels if c.category})
    workspace = WorkspaceSummary(
        name=workspace_name,
        channel_count=len(channels),
        categories=categories,
        channels=channels,
    )
    return workspace, anonymizer


def _parse_channel(data: dict, anonymizer: Anonymizer) -> ChannelSummary:
    channel = data["channel"]
    messages = data.get("messages", [])

    timestamps = sorted(m["timestamp"] for m in messages)
    reaction_counter: Counter[str] = Counter()
    for m in messages:
        for r in m.get("reactions", []):
            emoji = r.get("emoji", {}).get("name", "")
            if emoji:
                reaction_counter[emoji] += r.get("count", 1)

    stats = ChannelStats(
        message_count=len(messages),
        distinct_authors=len({m["author"]["id"] for m in messages}),
        first_message=timestamps[0][:10] if timestamps else None,
        last_message=timestamps[-1][:10] if timestamps else None,
        top_reactions=[e for e, _ in reaction_counter.most_common(5)],
        pinned_count=sum(1 for m in messages if m.get("isPinned")),
    )

    samples = [_to_sample(m, anonymizer) for m in _select_samples(messages)]

    return ChannelSummary(
        name=channel["name"],
        category=channel.get("category"),
        topic=channel.get("topic"),
        stats=stats,
        samples=samples,
    )


def _select_samples(messages: list[dict]) -> list[dict]:
    """Pinned messages first (they signal channel purpose), then most recent."""
    pinned = [m for m in messages if m.get("isPinned")]
    rest = [m for m in messages if not m.get("isPinned")]
    recent = rest[-(MAX_SAMPLES_PER_CHANNEL - len(pinned)):] if rest else []
    return (pinned + recent)[:MAX_SAMPLES_PER_CHANNEL]


def _to_sample(m: dict, anonymizer: Anonymizer) -> MessageSample:
    author = m["author"]
    content = anonymizer.scrub(m.get("content", ""))
    return MessageSample(
        author=anonymizer.pseudonym(author),
        timestamp=m["timestamp"][:16],
        content=content[:MAX_CONTENT_CHARS],
        is_pinned=bool(m.get("isPinned")),
        is_bot=bool(author.get("isBot")),
        reaction_emoji=[
            r.get("emoji", {}).get("name", "") for r in m.get("reactions", [])
        ][:5],
    )
