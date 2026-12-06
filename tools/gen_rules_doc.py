#!/usr/bin/env python3
"""Generate docs/rules.md from the rule catalog and the attribute table.

Run from the repository root:

    python3 tools/gen_rules_doc.py > docs/rules.md
"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from ifslens.rules import CATEGORY_TITLES, RULES  # noqa: E402
from ifslens.spec import ATTRIBUTES  # noqa: E402


def main() -> None:
    print("# Rule reference")
    print()
    print(
        "Every rule below is written against the QNX SDP 8.0 documentation. The "
        "\"source\" link opens the section that defines the behavior, so a review "
        "can check the claim instead of trusting the tool."
    )
    print()
    print("Severities: **error** fails `ifslens lint`; **warning** is a probable defect;")
    print("**note** is information (a merge notice, an intended duplicate).")
    print()
    print("| Rule | Severity | Title |")
    print("| --- | --- | --- |")
    for rule in RULES.values():
        print(f"| [{rule.id}](#{rule.anchor}) | {rule.severity} | {rule.title} |")
    print()

    for category, title in CATEGORY_TITLES.items():
        rules = [r for r in RULES.values() if r.category == category]
        if not rules:
            continue
        print(f"## {title}")
        print()
        for rule in rules:
            print(f"### {rule.id} — {rule.title}")
            print()
            print(f"**Severity:** {rule.severity}")
            print()
            print(rule.summary)
            print()
            print(f"Source: <{rule.doc}>")
            print()

    print("## mkifs attributes")
    print()
    print(
        "IFS Lens knows the full QNX SDP 8.0 attribute table. An attribute that is "
        "not here is reported as BLD010, with a suggestion when the name is a near "
        "miss for a real one."
    )
    print()
    print("| Attribute | Form | Applies to | What it does |")
    print("| --- | --- | --- | --- |")
    for spec in ATTRIBUTES.values():
        form = {"boolean": "`±name`", "value": "`name=value`", "both": "`±name` / `name=value`"}[spec.kind]
        hint = f" {spec.value_hint}" if spec.value_hint else ""
        print(f"| [`{spec.name}`]({spec.doc}) | {form}{hint} | {spec.applies_to} | {spec.summary} |")
    print()


if __name__ == "__main__":
    main()
