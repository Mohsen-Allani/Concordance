"""Invented documents shared by the tests.

Two sets: a scenario with mismatches (SCENARIO), which goes through L6 -> L8, and the
extractions of the native PDF of samples/ (NATIVE_*), as the model would return them.
"""

import copy

from concordance.comparison import compare_analysis, comparison_to_dict
from concordance.stages.normalization import normalize_document
from concordance.validation import report_to_dict, validate_document

SUPPLIER = {"name": "Central Hardware Supply", "code": None,
            "taxId": "1284563/A/M/000", "address": "12 Foundry Road"}
CUSTOMER = {"name": "Northfield Fabrication", "code": None,
            "taxId": "0731205/B/P/000", "address": "4 Mill Lane"}

NO_TOTALS = {"subtotal": None, "totalDiscount": None, "netSubtotal": None, "vatRate": None,
             "vatAmount": None, "stampDuty": None, "totalInclTax": None, "amountDue": None}


def line(reference, description, quantity, price, amount, discount=None):
    return {"reference": reference, "embeddedReferences": [],
            "description": description, "unit": "pcs", "quantity": quantity,
            "unitPrice": price, "discountRate": discount, "amount": amount,
            "vatRate": None, "deliveryDate": None}


# ------------------------------------------------- scenario with mismatches

SCENARIO_PO = {
    "number": "2214", "date": "12/07/2026", "supplier": SUPPLIER, "customer": CUSTOMER,
    "currency": "TND",
    "lines": [
        line("BOLT-1240", "HEX BOLT GALV CL 8.8 M12x40", "200", "0,185", "37,000"),
        line("2110160", "BLOCUS BRASS PADLOCK 60 MM", "24", "11,900", "285,600"),
        line("CT-14", "COPPER TUBE D14 4 M BAR", "6", "18,300", "109,800"),
    ],
    "totals": {**NO_TOTALS, "subtotal": "432,400", "netSubtotal": "432,400"},
}

SCENARIO_DN = {
    "number": "L-4471", "date": "21/07/2026", "supplier": SUPPLIER, "customer": CUSTOMER,
    "linkedReferences": {"poNumber": "2214"}, "currency": None,
    "lines": [
        line("BOLT-1240", "HEX BOLT GALV M12x40", "200", None, None),
        line("2110160", "BRASS PADLOCK 60MM", "20", None, None),      # quantity mismatch
    ],
}

SCENARIO_INVOICE = {
    "number": "F2026-412", "date": "24/07/2026", "supplier": SUPPLIER,
    "customer": CUSTOMER, "linkedReferences": {"poNumber": "2214"}, "currency": "TND",
    "lines": [
        line("BOLT-1240", "HEX BOLT GALV M12X40 DIN 933", "200", "0,185", "37,000"),
        line("2110160", "BRASS PADLOCK 60 MM", "24", "12,500", "300,000"),  # price mismatch
    ],
    "totals": {**NO_TOTALS, "subtotal": "337,000", "netSubtotal": "337,000"},
}

SCENARIO = {"PO": SCENARIO_PO, "DN": SCENARIO_DN, "Invoice": SCENARIO_INVOICE}


def run_chain(raws):
    """Raw extractions -> L6 -> L7 -> L8. Returns (doc_details, comparison) in the form
    expected by `save_analysis`."""
    validated, doc_details = {}, []
    for doc_type, raw in raws.items():
        report = validate_document(normalize_document(copy.deepcopy(raw)), doc_type)
        validated[doc_type] = report.corrected_document
        doc_details.append({"type": doc_type, "is_scanned": False,
                            "raw_extraction": raw, "validation": report_to_dict(report)})
    return doc_details, comparison_to_dict(compare_analysis(validated))


def seed_summary(comparison):
    return {"pdf": "uploads/PO-2214_hardware__test.pdf", "pages": 5,
            "status": "ok", "groups": [], "errors": [], "documents": [],
            "comparison": comparison["totals"]}


# ------------------------------------------------- native PDF of samples/

_SUPPLIER = {"name": "Meridian Metal Supply", "code": None, "taxId": "1234567/A/M/000",
             "address": "18 Harbour Industrial Park, 2035 Tunis, Tunisia"}
_CUSTOMER = {"name": "Bayside Machine Works", "code": None, "taxId": "9876543/B/N/000",
             "address": "7 Mateur Road, 7000 Bizerte, Tunisia"}

_ITEMS = [
    ("Galvanised steel sheet 2mm, 1000x2000", "15", "85.50", "1,282.50"),
    ("IPN 100 steel beam, 6m length", "8", "142.00", "1,136.00"),
    ("Stainless hex bolts M12x40, box of 100", "25", "18.75", "468.75"),
    ("Rutile welding electrodes 3.2mm, 5kg", "12", "32.40", "388.80"),
]
_TOTALS = {**NO_TOTALS, "subtotal": "3,276.05", "netSubtotal": "3,276.05",
           "vatRate": "19", "vatAmount": "622.45", "totalInclTax": "3,898.50"}


def _header(number, date):
    return {"number": number, "date": date, "supplier": _SUPPLIER,
            "customer": _CUSTOMER, "currency": "TND"}


NATIVE_EXTRACTIONS = {
    "PurchaseOrderExtract": {
        **_header("PO-2025/0142", "12/03/2025"),
        "lines": [line(None, d, q, p, a) for d, q, p, a in _ITEMS],
        "totals": _TOTALS,
    },
    "DeliveryNoteExtract": {
        **_header("DN-2025/0287", "18/03/2025"),
        "linkedReferences": {"poNumber": "PO-2025/0142"},
        "lines": [line(None, d, q, None, None) for d, q, _, _ in _ITEMS],
    },
    "InvoiceExtract": {
        **_header("INV-2025/0531", "20/03/2025"),
        "linkedReferences": {"poNumber": "PO-2025/0142", "dnNumber": "DN-2025/0287"},
        "lines": [line(None, d, q, p, a) for d, q, p, a in _ITEMS],
        "totals": _TOTALS,
    },
}
NATIVE_PAGE_TYPES = ["PO", "DN", "Invoice"]
