"""Minimal YAML shim to support simple key: value configs during tests.
This is NOT a full YAML parser. It implements `safe_load` and `load` (with optional Loader)
for the limited test cases (flat mappings with simple scalar values).
"""

def _parse_simple_mapping(s):
    out = {}
    for ln in s.splitlines():
        ln = ln.strip()
        if not ln or ln.startswith("#"):
            continue
        if ":" not in ln:
            continue
        k, v = ln.split(":", 1)
        k = k.strip()
        v = v.strip()
        # Simple type parsing
        if v.lower() in ("null", "none", "~"):
            val = None
        elif v.lower() in ("true", "false"):
            val = v.lower() == "true"
        else:
            # strip quotes
            if (v.startswith('"') and v.endswith('"')) or (v.startswith("'") and v.endswith("'")):
                val = v[1:-1]
            else:
                val = v
        out[k] = val
    return out


def safe_load(s):
    return _parse_simple_mapping(s)


def load(s, Loader=None):
    # Provide a safe default for tests. If a Loader is provided, ignore it.
    return safe_load(s)


def _dump_simple_mapping(d):
    lines = []
    for k, v in d.items():
        if v is None:
            sval = "null"
        elif isinstance(v, bool):
            sval = "true" if v else "false"
        else:
            sval = str(v)
            if " " in sval or sval == "":
                sval = '"' + sval.replace('"', '\\"') + '"'
        lines.append(f"{k}: {sval}")
    return "\n".join(lines) + "\n"


def safe_dump(d, stream=None):
    txt = _dump_simple_mapping(d)
    if stream is None:
        return txt
    stream.write(txt)
    return None
