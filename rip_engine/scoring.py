"""Item -> parameter -> control -> risk -> TRS -> grade.

Each function mirrors one block of the workbook. Cell references are in the docstrings.
"""
from .loader import DOMAINS


def item_score(rating):
    """Checklist!F: rating 0-5 -> 0-100. Blank (None) stays blank."""
    if rating is None:
        return None
    return rating / 5 * 100


def parameter_scores(ratings, checklist, exclude_blanks=False):
    """Checklist!H: weighted average of item scores within each parameter.

    Workbook behaviour: a blank item adds nothing to the top (SUM(G)) but its
    weight is still counted in the bottom (SUM(D)), so blanks act like 0.
    Fix B5 (exclude_blanks=True): a blank item's weight is left out of the bottom.
    If every item in a parameter is blank, the score is 0 either way (as in the
    workbook); the fixes log flags this case for a decision.

    Returns {(domain, parameter): {"score": float, "weight": parameter_weight}}.
    """
    points = {}
    weights = {}
    param_weight = {}
    for item in checklist:
        key = (item["domain"], item["parameter"])
        points.setdefault(key, 0.0)
        weights.setdefault(key, 0.0)
        param_weight[key] = item["parameter_weight"]

        score = item_score(ratings.get(item["id"]))
        if score is not None:
            points[key] += score * item["item_weight"]
        if score is not None or not exclude_blanks:
            weights[key] += item["item_weight"]

    return {
        key: {
            "score": points[key] / weights[key] if weights[key] else 0.0,
            "weight": param_weight[key],
        }
        for key in points
    }


def control_scores(params, overrides=None):
    """Input!F, H, B12: sum of (final parameter score x parameter weight) per domain.

    overrides: optional {parameter_name: score_0_to_100}, the workbook's
    Mode = "Manual" column. Without an override the checklist score is used.
    """
    overrides = overrides or {}
    control = {d: 0.0 for d in DOMAINS}
    for (domain, parameter), p in params.items():
        final = overrides.get(parameter, p["score"])
        control[domain] += final * p["weight"]
    return control


def risk_scores(control):
    """Input!B13: risk = 100 - control score."""
    return {d: 100 - control[d] for d in DOMAINS}


def total_risk_score(risk, domain_weights):
    """Calculations!B10: weighted sum of the three domain risks."""
    return sum(domain_weights[d] * risk[d] for d in DOMAINS)


def band(trs, labels):
    """Shared 75 / 50 / 25 banding used by B11, B18 and B19."""
    if trs >= 75:
        return labels[0]
    if trs >= 50:
        return labels[1]
    if trs >= 25:
        return labels[2]
    return labels[3]


def risk_grade(trs):
    """Calculations!B11."""
    return band(trs, ("Critical", "High", "Moderate", "Low"))
