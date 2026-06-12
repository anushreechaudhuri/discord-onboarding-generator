# Discord Onboarding Generator

Generates two draft onboarding documents from a chat-workspace export:

1. **Channels manifest**: every channel, what it's actually used for based on real activity, how active it is, and whether a new starter should join it by default. Output as JSON and CSV (imports cleanly into Google Sheets or Airtable).
2. **Norms guide**: a one-page draft of communication norms, grounded in observed usage rather than written from scratch.

Both are drafts for a human to edit. Instead of maintaining a channel list in a spreadsheet that drifts out of date, onboarding runs off the manifest, and re-running the tool keeps it current.

The demo parses a [DiscordChatExporter](https://github.com/Tyrrrz/DiscordChatExporter) JSON export. The parser is isolated in `pipeline/parsers/`, so a Slack export parser (different JSON shape, same idea) is a drop-in swap; both produce the same normalized models.

## Quickstart

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
echo "ANTHROPIC_API_KEY=sk-..." > .env
.venv/bin/python run.py <export_dir>
```

Requires Python 3.10+. Artifacts land in `out/` and are copied into `viewer/public/data/`. If you don't have an export handy, `examples/` has the three artifacts generated from a real (public, anonymized) Discord server.

View them:

```bash
cd viewer && npm install && npm run dev
```

The viewer is a static Vite/React page: manifest table, norms guide, download buttons. Nothing else. It deploys to Vercel as-is if you want a hosted copy.

## How it works

```
export dir ─→ parser (per-platform) ─→ normalized pydantic models
                                          │  authors pseudonymized,
                                          │  @-mentions and known handles scrubbed
                                          ▼
                              2 LLM calls (schema-validated via pydantic)
                                          │
                                          ▼
                       out/manifest.json + manifest.csv + norms_guide.md
```

- Generation is schema-validated: the LLM must return objects matching the pydantic schemas in `pipeline/models.py` (`client.messages.parse`, one retry on validation failure). The output schemas have no author-name fields.
- What it can infer: channel purpose (topic plus message content), activity level (volume, recency, distinct posters), announcement-vs-discussion patterns, reaction conventions, naming conventions.
- What it can't: full membership (exports only show posters, not readers), private channels and DMs, channel permissions, who should join what by role. The default-vs-team-specific call is a qualified recommendation with stated evidence, for a human to confirm. The norms guide lists its own blind spots.

## Privacy

- Everything runs locally; the export never leaves your machine except the LLM calls.
- Authors are mapped to stable pseudonyms (member-1, member-2…) before the LLM sees anything. @-mentions and all known handles/nicknames (including word parts) are scrubbed from message text.
- A post-generation check scans both artifacts for any known handle and refuses to write output if one appears.
- Residual risk: a name typed in free text that isn't any member's handle can't be caught mechanically. The generation prompt forbids including personal names, and the artifacts are drafts a human reviews before use.
- This demo uses a personal Anthropic API key. For an organizational deployment, the LLM step should be a local model or an API under an enterprise agreement with appropriate data-processing terms. Inputs should be limited to public channels, consistent with what standard workspace exports contain.

## Mapping this to Slack

The demo runs on a Discord export, but the design assumes Slack:

**Exports.** Workspace Owners/Admins run exports from Workspace settings → Import & export data. Free/Pro plans export public channels only, as JSON: one folder per channel, one file per day of messages, with `channels.json` and `users.json` for metadata (user IDs resolve to names via `users.json`). Business+ can apply to Slack for self-serve export of private channels and DMs, which requires justification and Primary Owner approval; Enterprise Grid (now Enterprise+) adds org-level exports with custom scoping. So the public-channels-only constraint here matches what a standard Slack export gives you anyway.

**What Slack already offers for onboarding.** Admins can set default channels that new members auto-join (public channels only; everyone joins #general). User groups can carry up to 100 default channels, so adding someone to @ops-team adds them to the ops channel set: this is the closest native fit for "team-specific" channels. Workflow Builder (paid plans) can trigger welcome messages when someone joins a channel. Donut and GreetBot cover buddy-pairing and welcome sequences.

Those features handle the mechanics of adding people to channels. The open question is which channels belong in the default list, and keeping that decision current as the workspace changes. The manifest covers that gap: generate it from the workspace, have a human confirm it, then push the confirmed defaults into Slack's default-channel setting and user groups.

## Project layout

```
pipeline/
  models.py          # normalized models + LLM output schemas (pydantic)
  parsers/discord.py # DiscordChatExporter JSON → normalized models
  anonymize.py       # pseudonyms + handle scrubbing
  generate.py        # schema-validated LLM calls + name-leak check
  export.py          # JSON / CSV / markdown writers
run.py               # CLI entry point
viewer/              # static Vite/React viewer
```
