"""Semantic gate: a right of veto on a proposed match.

Text similarity does not see meaning: "blue pen" and "red pen" look 90% alike and are
two different items. An embedding model cannot propose a match reliably, because it
accepts too much, but it can refuse one.

The component is therefore a veto, and it is optional: if the model is not installed,
it gives no opinion and the matching works without it. It never applies against a
shared reference, since a direct proof comes before the opinion of a model.
"""

VETO_THRESHOLD = 0.45          # below this proximity of meaning, the match is refused
MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


class SemanticGate:
    """Semantic veto. `SemanticGate.load()` returns None if it is not available."""

    def __init__(self, model, threshold=VETO_THRESHOLD):
        self._model = model
        self._threshold = threshold
        self._cache = {}

    @classmethod
    def load(cls, name=MODEL, threshold=VETO_THRESHOLD):
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError:
            return None
        try:
            return cls(SentenceTransformer(name), threshold)
        except Exception:
            return None

    def _vector(self, text):
        if text not in self._cache:
            self._cache[text] = self._model.encode(text, normalize_embeddings=True)
        return self._cache[text]

    def proximity(self, a, b):
        if not a or not b:
            return None
        va, vb = self._vector(a), self._vector(b)
        return round(float(sum(x * y for x, y in zip(va, vb))), 3)

    def rejects(self, a, b):
        """True if the two descriptions are too far apart in meaning."""
        score = self.proximity(a, b)
        return score is not None and score < self._threshold
