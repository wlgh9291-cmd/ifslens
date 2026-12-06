"""SARIF 2.1.0 output so findings show up in GitHub code scanning.

Uploading the SARIF file from a workflow turns IFS Lens findings into inline
annotations on the pull request that changed the build file.
"""

from __future__ import annotations

import os
from typing import Any

from ..rules import RULES
from . import Report

SARIF_SCHEMA = "https://json.schemastore.org/sarif-2.1.0.json"
LEVEL = {"error": "error", "warning": "warning", "info": "note"}


def render(report: Report) -> dict[str, Any]:
    used = sorted({d.rule_id for f in report.files for d in f.diagnostics})
    rules = [
        {
            "id": rule_id,
            "name": RULES[rule_id].title.replace(" ", ""),
            "shortDescription": {"text": RULES[rule_id].title},
            "fullDescription": {"text": RULES[rule_id].summary},
            "helpUri": RULES[rule_id].doc,
            "defaultConfiguration": {"level": LEVEL[RULES[rule_id].severity]},
            "properties": {"category": RULES[rule_id].category},
        }
        for rule_id in used
        if rule_id in RULES
    ]

    results = []
    for result in report.files:
        uri = os.path.relpath(result.path) if result.path else result.path
        for diag in result.diagnostics:
            results.append(
                {
                    "ruleId": diag.rule_id,
                    "level": LEVEL.get(diag.severity, "warning"),
                    "message": {"text": diag.message},
                    "locations": [
                        {
                            "physicalLocation": {
                                "artifactLocation": {"uri": uri, "uriBaseId": "%SRCROOT%"},
                                "region": {
                                    "startLine": diag.span.start.line + 1,
                                    "startColumn": diag.span.start.col + 1,
                                    "endLine": diag.span.start.line + 1,
                                    "endColumn": diag.span.end_col + 1,
                                },
                            }
                        }
                    ],
                    "properties": {
                        "hint": diag.hint or "",
                        "category": diag.category,
                    },
                }
            )

    return {
        "$schema": SARIF_SCHEMA,
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "IFS Lens",
                        "informationUri": "https://github.com/",
                        "version": report.version,
                        "rules": rules,
                    }
                },
                "results": results,
            }
        ],
    }
