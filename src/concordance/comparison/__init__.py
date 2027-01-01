"""L8: matching and comparison of the documents."""

from concordance.serialize import to_plain as comparison_to_dict

from .engine import compare_analysis
from .overrides import OverrideError
from .semantic import SemanticGate

__all__ = ["compare_analysis", "comparison_to_dict", "SemanticGate",
           "OverrideError"]
