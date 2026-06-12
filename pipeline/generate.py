"""LLM generation step: workspace summary in, schema-validated artifacts out.

Uses client.messages.parse() so responses are validated against the pydantic
schemas; one retry on validation failure. A final scan rejects any output
that contains a known real handle (belt and suspenders on top of the
anonymized inputs and name-free schemas).
"""

import os

import anthropic
from dotenv import load_dotenv

from pipeline.models import ChannelsManifest, NormsGuide, WorkspaceSummary

MODEL = os.environ.get("GENERATOR_MODEL", "claude-opus-4-8")

SYSTEM = """You analyze chat-workspace activity to draft onboarding documents.
All author identities are pseudonyms (member-1, bot-1). Never invent, guess,
or include any real personal name or handle. Never quote a message in a way
that could identify an individual. Calibrate every claim to the evidence:
where the data is thin or a judgment call is needed, say so plainly and mark
it for human review. These documents are explicitly drafts for a human editor.
Write concisely."""

MANIFEST_PROMPT = """Below is a summary of every channel in a workspace export:
metadata, activity stats, and a sample of recent and pinned messages.

Produce a channels manifest for onboarding new starters. For each channel,
infer its actual purpose from the observed activity (not just the name),
rate its activity level, and recommend whether a new starter should join it
by default, whether it is team/role-specific, or whether a human needs to
decide (use needs_review when the signal is weak). Note: the export only
shows people who posted, not full membership or readers, so frame evidence
accordingly.

{workspace_json}"""

NORMS_PROMPT = """Below is a summary of every channel in a workspace export:
metadata, activity stats, and a sample of recent and pinned messages.

Draft a one-page communication norms guide for new starters, grounded only
in how people actually use this workspace: where different kinds of
discussion happen, channel naming and category conventions, how
announcements vs discussion are handled, emoji/reaction usage, and posting
etiquette you can actually observe. Do not invent norms the data doesn't
support. The export covers public channels only and shows posters, not
readers, so include explicit limitations a human editor must fill in
(e.g. DM norms cannot be inferred).

{workspace_json}"""


def _parse(client: anthropic.Anthropic, prompt: str, schema):
    last_error = None
    for _ in range(2):
        try:
            response = client.messages.parse(
                model=MODEL,
                max_tokens=16000,
                system=SYSTEM,
                messages=[{"role": "user", "content": prompt}],
                output_format=schema,
            )
            return response.parsed_output
        except Exception as e:  # validation or transient API failure: one retry
            last_error = e
    raise RuntimeError(f"Generation failed after retry: {last_error}")


def generate_artifacts(
    workspace: WorkspaceSummary, known_names: set[str]
) -> tuple[ChannelsManifest, NormsGuide]:
    load_dotenv()
    client = anthropic.Anthropic()
    workspace_json = workspace.model_dump_json(indent=1)

    manifest = _parse(client, MANIFEST_PROMPT.format(workspace_json=workspace_json), ChannelsManifest)
    norms = _parse(client, NORMS_PROMPT.format(workspace_json=workspace_json), NormsGuide)

    # Bot/webhook display names can coincide with channel or workspace terms
    # ("Community Updates" vs #community-updates); those aren't personal names,
    # so exclude them from the leak check rather than flag legitimate channel
    # references.
    terms = _workspace_terms(workspace)
    checkable = {n for n in known_names if n.lower() not in terms}
    for artifact in (manifest, norms):
        verify_no_names(artifact.model_dump_json(), checkable)
    return manifest, norms


def _workspace_terms(workspace: WorkspaceSummary) -> set[str]:
    import re

    terms: set[str] = set()
    sources = [workspace.name, *(c.name for c in workspace.channels), *workspace.categories]
    for source in sources:
        terms.add(source.lower())
        terms.add(source.replace("-", " ").lower())
        terms.update(re.split(r"[\s_.\-]+", source.lower()))
    return {n for n in terms if n}


def verify_no_names(text: str, known_names: set[str]) -> None:
    import re

    lowered_names = {n.lower() for n in known_names if len(n) >= 3}
    leaked = sorted(
        n for n in lowered_names if re.search(rf"\b{re.escape(n)}\b", text, re.IGNORECASE)
    )
    if leaked:
        raise RuntimeError(
            f"Generated output contains known handle(s) {leaked}; refusing to write artifacts."
        )
