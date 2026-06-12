"""Pseudonymize authors and scrub identifying strings from message content.

Two-pass: callers register every author/mention name in the export first
(register_person), so scrubbing covers people who appear later in the data.
Authors map to stable pseudonyms (member-1, member-2...). Multi-word
nicknames are also scrubbed word-by-word so first names typed informally
in messages get caught. The same known-name list backs a final scan of the
generated artifacts (see generate.verify_no_names).
"""

import re

MIN_NAME_LEN = 3


class Anonymizer:
    def __init__(self) -> None:
        self._by_id: dict[str, str] = {}
        self._known_names: set[str] = set()
        self._pattern: re.Pattern | None = None

    def register_person(self, person: dict) -> None:
        for key in ("name", "nickname"):
            value = person.get(key)
            if not value:
                continue
            self._known_names.add(value)
            for part in re.split(r"[\s_.\-]+", value):
                if len(part) >= MIN_NAME_LEN:
                    self._known_names.add(part)
        self._pattern = None

    def pseudonym(self, author: dict) -> str:
        author_id = author["id"]
        if author_id not in self._by_id:
            label = "bot" if author.get("isBot") else "member"
            n = sum(1 for v in self._by_id.values() if v.startswith(label)) + 1
            self._by_id[author_id] = f"{label}-{n}"
        return self._by_id[author_id]

    def scrub(self, content: str) -> str:
        content = re.sub(r"<@!?\d+>", "@member", content)
        content = re.sub(r"@\w+", "@member", content)
        if self._pattern is None and self._known_names:
            names = sorted(self._known_names, key=len, reverse=True)
            self._pattern = re.compile(
                r"\b(" + "|".join(re.escape(n) for n in names) + r")\b",
                re.IGNORECASE,
            )
        if self._pattern is not None:
            content = self._pattern.sub("member", content)
        return content

    @property
    def known_names(self) -> set[str]:
        return set(self._known_names)
