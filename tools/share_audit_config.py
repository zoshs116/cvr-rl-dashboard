"""Resolve the private fixture IDs used by the optional share browser audits."""
import json
import os
from pathlib import Path
import re


def share_id(kind):
    variable = f'CVR_AUDIT_{kind.upper()}_ID'
    value = os.environ.get(variable)
    config = Path(__file__).resolve().parents[1] / '.share-audit.json'
    if value is None and config.is_file():
        value = json.loads(config.read_text(encoding='utf-8')).get(kind)
    if not isinstance(value, str) or not re.fullmatch('[a-f0-9]{32}', value):
        raise SystemExit(f'Set {variable} to the matching test share ID before running the browser audit.')
    return value
