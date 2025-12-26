#!/usr/bin/env python3
import os
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    print("Missing dependencies. Please install with: pip install pyyaml")
    sys.exit(2)

ROOT = Path(__file__).resolve().parents[1]
ENVS = ROOT / "environments"
OUT = ROOT.parent / "ansible"
INV_DIR = OUT / "inventory"
GV_DIR = OUT / "group_vars"
HV_DIR = OUT / "host_vars"


def ensure_dirs():
    INV_DIR.mkdir(parents=True, exist_ok=True)
    GV_DIR.mkdir(parents=True, exist_ok=True)
    HV_DIR.mkdir(parents=True, exist_ok=True)


def load_yaml(path: Path):
    with path.open() as f:
        return yaml.safe_load(f)


def build_inventory():
    inventory = {"all": {"children": {}}}
    for env_dir in sorted([d for d in ENVS.iterdir() if d.is_dir()]):
        env = load_yaml(env_dir / "env.yml") if (env_dir / "env.yml").exists() else {"env_id": env_dir.name}
        env_group = f"env_{env['env_id']}"
        inventory["all"]["children"].setdefault(env_group, {"children": {}, "hosts": {}})
        sites_dir = env_dir / "sites"
        if sites_dir.exists():
            for site_dir in sorted([d for d in sites_dir.iterdir() if d.is_dir()]):
                site = load_yaml(site_dir / "site.yml") if (site_dir / "site.yml").exists() else {"site_id": site_dir.name}
                site_group = f"site_{site['site_id']}"
                inventory["all"]["children"][env_group]["children"].setdefault(site_group, {"hosts": {}, "children": {}})
                # devices
                devices_doc = load_yaml(site_dir / "devices.yml") if (site_dir / "devices.yml").exists() else {"devices": []}
                devices = devices_doc["devices"] if isinstance(devices_doc, dict) else devices_doc
                for dev in devices:
                    hostname = dev.get("hostname", dev["device_id"])  # fall back to device_id
                    inventory["all"]["children"][env_group]["children"][site_group]["hosts"][hostname] = {}
                    # group by role and os
                    role_group = f"role_{dev['role_ref']}"
                    os_group = f"os_{dev['os']}"
                    inventory["all"]["children"].setdefault(role_group, {"hosts": {}})
                    inventory["all"]["children"][role_group]["hosts"][hostname] = {}
                    inventory["all"]["children"].setdefault(os_group, {"hosts": {}})
                    inventory["all"]["children"][os_group]["hosts"][hostname] = {}
                    # host_vars
                    hv = {
                        "ansible_host": dev.get("mgmt", {}).get("ip"),
                        "device_id": dev["device_id"],
                        "os": dev["os"],
                        "role": dev["role_ref"],
                        "env": env["env_id"],
                        "site": site["site_id"],
                    }
                    (HV_DIR / f"{hostname}.yml").write_text(yaml.safe_dump(hv, sort_keys=False))
        # group_vars per env/os as placeholders
        (GV_DIR / f"{env_group}.yml").write_text(yaml.safe_dump({"env_id": env.get("env_id")}, sort_keys=False))
    return inventory


def main():
    ensure_dirs()
    inv = build_inventory()
    out_file = INV_DIR / "intent.yml"
    out_file.write_text(yaml.safe_dump(inv, sort_keys=False))
    print(f"Wrote inventory: {out_file}")
    print(f"Group vars: {GV_DIR}")
    print(f"Host vars:  {HV_DIR}")


if __name__ == "__main__":
    sys.exit(main())
