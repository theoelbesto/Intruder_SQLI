# Debian LFS-style Generators

This repository provides **three Python generator tools**:

1. `tool/generate_lfs_debian.py`
2. `tool/generate_lfs_debian_kvm.py`
3. `tool/generate_lfs_debian_kvm_pam.py`

Each tool creates a workspace with:
- `config.env`
- `BUILD_PLAN.md`
- executable scripts for each build phase

## Usage

```bash
python3 tool/generate_lfs_debian.py --output /tmp/lfs-debian
python3 tool/generate_lfs_debian_kvm.py --output /tmp/lfs-debian-kvm
python3 tool/generate_lfs_debian_kvm_pam.py --output /tmp/lfs-debian-kvm-pam
```

## Goal

The tools implement an LFS-inspired stepwise process while producing Debian-based root filesystems.
