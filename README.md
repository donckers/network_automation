# Intention-Based Network Automation

Define and deploy network configurations using a declarative, intent-driven model compatible with Ansible, Batfish, and pyATS.

## Overview

This directory contains:
- **Intent definitions**: Human-friendly YAML describing environments, sites, devices, VRFs, segments, routing, WAN, and EVPN fabric constructs
- **Validation tools**: Schema validation and linting before deployment
- **Inventory generation**: Dynamic Ansible inventory from intent
- **Extensible catalogs**: Role, service, policy definitions for reuse across environments

## Quick Start

### 1. Install dependencies
```bash
pip install pyyaml jsonschema ansible
```

### 2. Validate intent
```bash
/opt/homebrew/Caskroom/miniconda/base/bin/python intent/tools/validate_intent.py
```

### 3. Generate Ansible inventory and vars
```bash
/opt/homebrew/Caskroom/miniconda/base/bin/python intent/tools/generate_inventory.py
```

Output lands in `ansible/inventory/intent.yml`, `ansible/host_vars/`, and `ansible/group_vars/`.

## Directory Structure

```
intent/
├── catalogs/              # Global reusable definitions
│   ├── roles.yml          # Device role catalog
│   ├── services.yml       # Service templates (NTP, syslog, SNMP, telemetry)
│   ├── policies.yml       # Policy sets (ACL, IPsec, QoS)
│   └── platform_maps.yml  # OS/platform capabilities
├── schemas/               # JSONSchema validation
│   ├── environment.schema.json
│   ├── site.schema.json
│   ├── device.schema.json
│   ├── interface.schema.json
│   ├── segment.schema.json
│   ├── vrf.schema.json
│   ├── routing.schema.json
│   ├── fabric.schema.json
│   ├── wan.schema.json
│   ├── link.schema.json
│   ├── services.schema.json
│   └── security.schema.json
├── environments/          # Intent per environment
│   ├── env-b_branch-wan/
│   │   ├── env.yml
│   │   └── sites/
│   │       └── site-br01/
│   │           ├── site.yml
│   │           ├── devices.yml
│   │           ├── vrfs.yml
│   │           └── wan.yml
│   └── env-d_dc-evpn/
│       ├── env.yml
│       ├── fabric.yml      # Fabric-level EVPN/VXLAN definitions
│       └── sites/
│           └── site-dc1/
│               ├── site.yml
│               ├── devices.yml
│               ├── segments.yml
│               └── vrfs.yml
└── tools/
    ├── validate_intent.py     # Schema validation
    └── generate_inventory.py  # Ansible inventory builder

ansible/
├── inventory/
│   └── intent.yml         # Generated inventory
├── group_vars/
│   ├── os_iosxe.yml
│   ├── os_nxos.yml
│   ├── role_branch-edge.yml
│   └── ...
└── host_vars/
    ├── br1-r1.yml
    ├── dc1-leaf1.yml
    └── ...
```

## Core Concepts

### Entities & IDs

- **Environment** (`env_id`): Logical domain (HQ, Branch WAN, Campus, DC EVPN)
- **Site** (`site_id`): Physical/logical location; belongs to one environment
- **Device** (`device_id`): Network node with `os`, `platform`, `role_ref`, `mgmt`, `interfaces`
- **Role** (`role_ref`): Behavior profile (e.g., `branch-edge`, `dc-leaf`)
- **Interface**: OpenConfig-style per-device interface with `name`, `type`, `enabled`, `description`, references to `segment_ref` or `vrf_ref`
- **Segment/VLAN** (`segment_id`): L2 segment with `vlan_id`, optional `ip_gateway`, `dhcp_ref`, `acl_ref`, `vrf_ref`
- **VRF** (`vrf_id`): L3 network-instance with `rd`, `rt_import`, `rt_export`, `afis`, optional `vni` (DC)
- **Link**: Point-to-point binding of two interfaces across devices
- **Routing**: OSPF/BGP configuration per site
- **Fabric** (EVPN/VXLAN): Defines spine/leaf roles, NVE, VNIs, EVPN BGP neighbors
- **WAN**: IPsec/DMVPN tunnels, routing over tunnels

### References & Scoping

- IDs follow `^[a-z0-9-_.]+$` pattern; globally unique for `env_id`, `site_id`, `device_id`
- References use `ref:` keys (e.g., `role_ref: branch-edge`, `segment_ref: vlan-10`, `vrf_ref: tenant-blue`)
- Precedence: **Global catalogs** → **Environment overlays** → **Site overrides** → **Device overrides** (least preferred)

### Platform Extensions

Use `platform_ext.<vendor>` blocks for OS-specific features:
- **IOS XE**: `platform_ext.iosxe.ip_routing`, crypto profiles
- **NX-OS**: `platform_ext.nxos.features: [bgp, nv overlay]`

Keep core model portable; isolate vendor-specific config in extensions.

## Examples

### Branch WAN Site (IOS XE, IPsec)

**env-b_branch-wan/env.yml**
```yaml
env_id: env-b_branch-wan
type: branch
services_ref: [default]
policies_ref: [wan-default]
```

**sites/site-br01/devices.yml**
```yaml
devices:
  - device_id: br1-r1
    hostname: br1-r1
    os: iosxe
    role_ref: branch-edge
    mgmt: { ip: 10.0.1.11, vrf: MGMT }
    interfaces:
      - name: GigabitEthernet0/0
        type: ethernetCsmacd
        enabled: true
        description: Internet uplink
      - name: Tunnel10
        type: tunnel
        enabled: true
        vrf_ref: WAN
```

**sites/site-br01/wan.yml**
```yaml
wan:
  tunnels:
    - tunnel_id: tnl-br01-10
      type: ipsec
      endpoints:
        - device_ref: br1-r1
          public_ip: 198.51.100.11
          interface: GigabitEthernet0/0
      ike:
        version: v2
        crypto: aes256-sha256
      ipsec:
        transform_set: aes256-sha256
        mode: tunnel
```

### DC EVPN Fabric (NX-OS)

**env-d_dc-evpn/fabric.yml**
```yaml
fabric:
  fabric_id: dc1
  roles:
    spine: [dc1-sp1, dc1-sp2]
    leaf: [dc1-leaf1, dc1-leaf2]
  nve:
    source_interface: loopback1
    ingress_replication: static
  vnis:
    - vni: 10010
      type: l2
      vlan_ref: vlan-10
    - vni: 50001
      type: l3
      vrf_ref: tenant-blue
  evpn_bgp:
    asn: 65010
    neighbors:
      - device_ref: dc1-sp1
        peer_ip: 10.255.0.1
        remote_as: 65010
        route_reflector: true
```

**sites/site-dc1/vrfs.yml**
```yaml
vrfs:
  - vrf_id: tenant-blue
    rd: "65010:50001"
    rt_import: ["65010:50001"]
    rt_export: ["65010:50001"]
    afis: [ipv4, ipv6]
    vni: 50001
```

## Ansible Integration

### Generated Inventory Groups
- `env_<env_id>`: All devices in an environment
- `site_<site_id>`: All devices in a site
- `role_<role_ref>`: Devices by role (e.g., `role_branch-edge`, `role_dc-leaf`)
- `os_<os>`: Devices by OS (e.g., `os_iosxe`, `os_nxos`)

### Host Variables (example `br1-r1.yml`)
```yaml
ansible_host: 10.0.1.11
device_id: br1-r1
os: iosxe
role: branch-edge
env: env-b_branch-wan
site: site-br01
```

### Next Steps
1. **Write playbooks**: Use `cisco.ios`, `cisco.nxos` collections to render and apply config from intent
2. **Render configs**: Jinja2 templates consuming intent → write to `../network_environments/<env>/snapshots/proposed/`
3. **Validate with Batfish**: Load proposed configs for topology modeling and policy assertions
4. **Offline behavior checks**: Use existing `pyats/job_offline.py` to parse and test rendered configs

## Validation Pipeline

```bash
# 1. Schema validation
python intent/tools/validate_intent.py

# 2. Generate inventory
python intent/tools/generate_inventory.py

# 3. Render configs (future: playbook or Jinja CLI)
# ansible-playbook render_configs.yml

# 4. Batfish analysis
# batfish_client.py --snapshot proposed

# 5. pyATS offline tests
# cd ../network_environments/env-b_branch-wan/pyats
# pyats run job job_offline.py --testbed-file testbed.yaml
```

## Extensibility

### Adding New Constructs
1. Define schema in `schemas/<construct>.schema.json`
2. Add catalog entry in `catalogs/<construct>.yml`
3. Update `validate_intent.py` to check new files
4. Update `generate_inventory.py` to extract new vars

### Adding New Environments
```bash
mkdir -p intent/environments/env-c_campus/sites/site-main
touch intent/environments/env-c_campus/env.yml
touch intent/environments/env-c_campus/sites/site-main/site.yml
# ... populate devices, segments, routing, etc.
```

### Overlays
Environment-specific overrides without modifying global catalogs:
```yaml
# env-d_dc-evpn/overlays/stricter-snmp.yml
service_sets:
  default:
    snmp:
      communities:
        - name: dc-readonly
          ro: true
```

Reference in `env.yml`:
```yaml
overlays: [stricter-snmp]
```

## License & Disclaimer

See top-level `../network_environments/README.md` for MIT License and liability disclaimers.

## Contributing

This is a learning and practice repository. Feel free to fork, extend, and adapt for your bespoke networks. PRs welcome for new schemas, playbooks, or validation enhancements.
