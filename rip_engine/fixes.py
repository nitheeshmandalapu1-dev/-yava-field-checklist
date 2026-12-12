"""Fix switches for corrected mode. Each switch matches one entry in docs/fixes_log.md.

workbook mode  -> no fixes (reproduces the workbook exactly)
corrected mode -> DEFAULT_CORRECTED fixes, unless a `fixes` list is passed

To approve a fix: add its id to DEFAULT_CORRECTED and update its test.
"""

# Every fix the engine knows how to apply, with the fixes log entry it implements.
KNOWN_FIXES = {
    "B1": "ELV = likelihood x exposure x impact (Calculations!B16)",
    "B2": "Impact adds downtime cost, not exposure factor (Calculations!B15)",
    "B3A": "Likelihood uses threat (B12) and accessibility (B13) (Calculations!B12)",
    "B3B": "Option A plus multiply by historical incident factor (Calculations!B12)",
    "B4": "Required conditions read the dominant driver (Calculations!B20)",
    "B5": "Blank ratings are left out of the parameter divisor (Checklist!H)",
}
# B6 (domain weights must sum to 1) is always on, in both modes: it rejects bad input.
#   Approved by Sumit, 10 Nov 2026.
# B3: decided to keep the current likelihood formula. B3A and B3B stay available
#   as options but are not part of corrected mode.
# B5 (blank ratings), B7 (tie rule) and B8 (physical risk in likelihood) wait for
#   a methodology decision. B5 is built but off; B7 and B8 are not built.

# Approved by Sumit, 10 Nov 2026: B1, B2, B4 (and B6, which is always on).
DEFAULT_CORRECTED = ("B1", "B2", "B4")


def resolve(mode, fixes=None):
    """Return the set of fix ids to apply for this request."""
    if mode == "workbook":
        if fixes:
            raise ValueError("fixes can only be used with mode='corrected'")
        return frozenset()
    chosen = frozenset(DEFAULT_CORRECTED if fixes is None else fixes)
    unknown = chosen - set(KNOWN_FIXES)
    if unknown:
        raise ValueError(f"unknown fixes: {sorted(unknown)}; known: {sorted(KNOWN_FIXES)}")
    if {"B3A", "B3B"} <= chosen:
        raise ValueError("choose one of B3A or B3B, not both")
    return chosen
