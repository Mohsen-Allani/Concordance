"""Fake Gemini client: the whole pipeline can be tested without a network.

It recognises the calling stage from the request: the classification sends an image and
a prompt, the extraction adds a JSON schema whose title names the type of document.
"""

import json
from types import SimpleNamespace


class FakeGemini:
    def __init__(self, page_types, extractions):
        self._page_types = list(page_types)
        self._extractions = extractions       # {schema title -> dict}
        self.calls = {"classification": 0, "extraction": 0}
        self.models = SimpleNamespace(generate_content=self._generate)

    def _generate(self, model, contents, config):
        schema = getattr(config, "response_json_schema", None)
        if schema:
            self.calls["extraction"] += 1
            return SimpleNamespace(text=json.dumps(self._extractions[schema["title"]]))
        page = self.calls["classification"]
        self.calls["classification"] += 1
        return SimpleNamespace(
            text=json.dumps({"type": self._page_types[page], "confidence": 0.99}))
