"""L5: structured reading of one document, asked to the model."""

import json
from pathlib import Path

from google.genai import types

PROMPT = """You extract data from business documents.

All the pages provided belong to THE SAME document: gather the lines and the
totals across the pages, even if they are spread out or out of order.

Work in two steps:
1. the table of product lines;
2. a separate look at the header and the footer for the isolated fields
   (number, dates, tax identifiers, totals, amount due).

Copy every number, amount and date exactly as printed, without reformatting or
converting it.

If a piece of information is absent, unreadable or uncertain, return null.
Never guess a plausible value.
"""


def extract_document(client, model: str, image_paths: list[Path],
                     schema: dict) -> dict:
    parts = [types.Part.from_bytes(data=p.read_bytes(), mime_type="image/png")
             for p in image_paths]
    parts.append(PROMPT)
    response = client.models.generate_content(
        model=model,
        contents=parts,
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_json_schema=schema,
            temperature=0,
        ),
    )
    return json.loads(response.text)
