#!/usr/bin/env python3
import os
import sys
import json
from pathlib import Path

try:
    import yaml
    from jsonschema import Draft202012Validator
except ImportError:
    print("Missing dependencies. Please install with: pip install pyyaml jsonschema")
    sys.exit(2)

ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = ROOT / "schemas"
ENVS = ROOT / "environments"

SCHEMA_FILES = {
    "env.yml": SCHEMAS / "environment.schema.json",
    "site.yml": SCHEMAS / "site.schema.json",
    "devices.yml": SCHEMAS / "device.schema.json",
    "segments.yml": SCHEMAS / "segment.schema.json",
    "vrfs.yml": SCHEMAS / "vrf.schema.json",
    "fabric.yml": SCHEMAS / "fabric.schema.json",
    "wan.yml": SCHEMAS / "wan.schema.json",
}


def load_yaml(path: Path):
    with path.open() as f:
        return yaml.safe_load(f)


def load_schema(path: Path):
    with path.open() as f:
        return json.load(f)


def validate_doc(doc, schema, ctx):
    validator = Draft202012Validator(schema)
    errors = sorted(validator.iter_errors(doc), key=lambda e: e.path)
    if errors:
        print(f"[FAIL] {ctx}: {len(errors)} error(s)")
        for e in errors:
            loc = "/".join([str(p) for p in e.path])
            print(f"  - {loc}: {e.message}")
        return False
    print(f"[OK]   {ctx}")
    return True


def main():
    if not ENVS.exists():
        print(f"No environments found at {ENVS}")
        return 1
    total = 0
    failed = 0
    for env_dir in ENVS.iterdir():
        if not env_dir.is_dir():
            continue
        # env.yml
        env_file = env_dir / "env.yml"
        if env_file.exists():
            total += 1
            doc = load_yaml(env_file)
            schema = load_schema(SCHEMA_FILES["env.yml"])
            ok = validate_doc(doc, schema, f"{env_file}")
            failed += 0 if ok else 1
        # fabric.yml (optional)
        fabric_file = env_dir / "fabric.yml"
        if fabric_file.exists():
            total += 1
            doc = load_yaml(fabric_file)
            schema = load_schema(SCHEMA_FILES["fabric.yml"])
            ok = validate_doc(doc, schema, f"{fabric_file}")
            failed += 0 if ok else 1
        # sites
        sites_dir = env_dir / "sites"
        if sites_dir.exists():
            for site_dir in sites_dir.iterdir():
                if not site_dir.is_dir():
                    continue
                for fname in ("site.yml", "devices.yml", "segments.yml", "vrfs.yml", "wan.yml"):
                    f = site_dir / fname
                    if f.exists():
                        total += 1
                        doc = load_yaml(f)
                        schema = load_schema(SCHEMA_FILES[fname])
                        # If devices.yml/segments.yml/vrfs.yml are lists under a key, unwrap
                        # e.g., devices: [ ... ]
                        if isinstance(doc, dict) and len(doc) == 1:
                            doc = list(doc.values())[0]
                        # Validate each item if list schema expected
                        if fname in ("devices.yml", "segments.yml", "vrfs.yml") and isinstance(doc, list):
                            ok_all = True
                            for i, item in enumerate(doc):
                                ok = validate_doc(item, schema, f"{f}#[{i}]")
                                ok_all = ok_all and ok
                            failed += 0 if ok_all else 1
                        else:
                            ok = validate_doc(doc, schema, f"{f}")
                            failed += 0 if ok else 1
    print(f"\nValidated {total} document(s); failures: {failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
