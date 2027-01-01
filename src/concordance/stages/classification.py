"""L3: type of each page, asked to the model."""

import json
from pathlib import Path

from google.genai import types

PROMPT = """You classify the pages of business documents, in any language.
Look at the page and decide its type.
Answer ONLY in JSON: {"type": "...", "confidence": 0.0}
type must be exactly one of: "PO", "DN", "Invoice", "OTHER".
PO = purchase order (in French: bon de commande), DN = delivery note (in French:
bon de livraison), Invoice = invoice (in French: facture).
confidence is a number between 0 and 1."""


def classify_page(client, model: str, image_path: Path) -> dict:
    response = client.models.generate_content(
        model=model,
        contents=[
            types.Part.from_bytes(data=image_path.read_bytes(),
                                  mime_type="image/png"),
            PROMPT,
        ],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            temperature=0,
        ),
    )
    return json.loads(response.text)
