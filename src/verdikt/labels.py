"""The words on the pages: titles, headings and status texts, in one place.

Words only. The case's own text (title, facts, names) comes from case.py, and the answer
sections' headings will come from outputs.py. Only the texts the pages use now are here; the
hearing page (#68) adds its own.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Labels:
    site_name: str = "Verdikt"
    case_number: str = "Case"  # shown before the case id: "Case TRB-JS-001"
    charge_sheet: str = "Charge sheet"
    defendant: str = "Defendant"
    deceased: str = "Deceased"
    what_happened: str = "What happened"
    agreed_facts: str = "Agreed factual record"
    question: str = "Question"
    hearings_unavailable: str = "Hearings are not available yet."


LABELS = Labels()
