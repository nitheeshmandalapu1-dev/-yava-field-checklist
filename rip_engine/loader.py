"""Load and validate the checklist and facility config files.

Pure: reads YAML and returns plain Python lists/dicts. No web or database code.
"""
from pathlib import Path

import yaml

DOMAINS = ("physical", "cyber", "operational")
REQUIRED_ITEM_FIELDS = ("id", "domain", "parameter", "parameter_weight", "item_weight")
WEIGHT_TOL = 1e-6


def load_checklist(path):
    """Return the checklist as a list of item dicts, after checking the weights."""
    items = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(items, list) or not items:
        raise ValueError(f"{path}: expected a non-empty list of checklist items")

    ids = set()
    item_sums = {}    # (domain, parameter) -> sum of item weights
    param_weight = {} # (domain, parameter) -> parameter weight
    for item in items:
        missing = [f for f in REQUIRED_ITEM_FIELDS if f not in item]
        if missing:
            raise ValueError(f"item {item.get('id')}: missing fields {missing}")
        if item["domain"] not in DOMAINS:
            raise ValueError(f"item {item['id']}: unknown domain {item['domain']!r}")
        if item["id"] in ids:
            raise ValueError(f"duplicate item id {item['id']}")
        ids.add(item["id"])

        key = (item["domain"], item["parameter"])
        item_sums[key] = item_sums.get(key, 0.0) + item["item_weight"]
        if param_weight.setdefault(key, item["parameter_weight"]) != item["parameter_weight"]:
            raise ValueError(f"parameter {key}: items disagree on parameter_weight")

    for key, total in item_sums.items():
        if abs(total - 1.0) > WEIGHT_TOL:
            raise ValueError(f"parameter {key}: item weights sum to {total}, not 1.0")
    for domain in DOMAINS:
        total = sum(w for (d, _), w in param_weight.items() if d == domain)
        if abs(total - 1.0) > WEIGHT_TOL:
            raise ValueError(f"domain {domain}: parameter weights sum to {total}, not 1.0")
    return items


def load_facility(path):
    """Return the facility (Control Center) inputs as a dict, after basic checks."""
    facility = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    for section in ("exposure", "domain_weights"):
        if section not in facility:
            raise ValueError(f"{path}: missing section {section!r}")

    weights = facility["domain_weights"]
    if set(weights) != set(DOMAINS):
        raise ValueError(f"{path}: domain_weights must have exactly {DOMAINS}")
    # Workbook only displays this check (Control Center B20); the engine enforces it.
    if abs(sum(weights.values()) - 1.0) > WEIGHT_TOL:
        raise ValueError(f"{path}: domain_weights sum to {sum(weights.values())}, not 1.0")
    return facility
