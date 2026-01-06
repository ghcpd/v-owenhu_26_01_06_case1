"""Tiny shim for PyYAML safe_load for test mode.
- Supports JSON (auto_test writes config as JSON which is valid YAML)
- Provides safe_load(obj) behavior for simple mappings
"""
import json


def safe_load(stream):
    if isinstance(stream, str):
        s = stream
    else:
        s = stream.read()
    # YAML is a superset of JSON; since auto_test writes JSON we can parse it
    return json.loads(s)

# provide yaml.load but warn — only for test shim
def load(stream):
    return safe_load(stream)
