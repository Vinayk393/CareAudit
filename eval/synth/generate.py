"""Six deliberately varied synthetic bill layouts. No real patient data."""

from dataclasses import dataclass


@dataclass(frozen=True)
class SyntheticBill:
    layout: str
    text: str
    expected_codes: tuple[str, ...]


def samples() -> tuple[SyntheticBill, ...]:
    return (
        SyntheticBill("itemized", "Date: 01/10/2026\n99214 25 1 $185.00 Office visit\n36415 1 $24.00 Venipuncture", ("99214", "36415")),
        SyntheticBill("table", "SERVICE DATE 01/11/2026\n71046 | Chest x-ray | 1 | $437.00\n80053 | Metabolic panel | 1 | $55.00", ("71046", "80053")),
        SyntheticBill("eob", "EOB 01/12/2026\n99213 1 $120.00 Established visit\n85025 1 $33.00 CBC", ("99213", "85025")),
        SyntheticBill("messy_ocr", "01/13/2026\n  93000   1  $45.00 ECG tracing\n72148 1 $1,250.00 MRI lumbar", ("93000", "72148")),
        SyntheticBill("compact", "01-14-2026\n36415 1 $24.00 Collection\n71046 1 $437.00 Radiology", ("36415", "71046")),
        SyntheticBill("modifier", "Date 01/15/2026\n99214 59 1 $185.00 Separate service\n80053 1 $55.00 Lab", ("99214", "80053")),
    )
