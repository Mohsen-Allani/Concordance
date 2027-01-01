"""Output of L7 and its JSON form."""

from dataclasses import dataclass, field, fields

from concordance.serialize import to_plain


@dataclass
class Check:
    name: str
    status: str            # ok | recovered | confirmed | warning | error
    message: str


@dataclass
class ValidationReport:
    verdict: str           # ok | corrected | review
    confidence: float
    components: dict = field(default_factory=dict)
    recovered: dict = field(default_factory=dict)
    suggestions: dict = field(default_factory=dict)
    checks: list = field(default_factory=list)
    solver: dict = field(default_factory=dict)
    certificate: dict = field(default_factory=dict)
    corrected_document: dict = field(default_factory=dict)


def report_to_dict(report):
    result = {f.name: to_plain(getattr(report, f.name)) for f in fields(report)}
    result["checks"] = [vars(check) for check in report.checks]
    return result
