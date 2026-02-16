#!/usr/bin/env python3
"""Generate an LFS-inspired Debian build workspace with KVM and PAM configuration."""

from __future__ import annotations

import argparse
import stat
from pathlib import Path
from textwrap import dedent


HOST_TOOLS = [
    "bash",
    "debootstrap",
    "chroot",
    "mount",
    "umount",
    "grub-mkrescue",
    "xorriso",
    "qemu-system-x86_64",
    "virt-install",
]


def write(path: Path, content: str, executable: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    if executable:
        path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def build_plan() -> str:
    return dedent(
        """\
        # LFS-Inspired Debian + KVM + PAM Build Plan

        1. Run `scripts/00_host_check.sh`
        2. Run `sudo scripts/10_create_rootfs.sh`
        3. Run `sudo scripts/20_prepare_chroot.sh`
        4. Run `sudo scripts/30_install_kvm_stack.sh`
        5. Run `sudo scripts/40_configure_pam.sh`
        6. Run `sudo scripts/50_finalize_image.sh`

        Output ISO: `output/debian-lfs-kvm-pam.iso`
        """
    )


def config_env(release: str, arch: str, mirror: str) -> str:
    return dedent(
        f"""\
        export RELEASE={release}
        export ARCH={arch}
        export MIRROR={mirror}

        export WORKDIR=${{WORKDIR:-$PWD/work}}
        export ROOTFS=${{ROOTFS:-$PWD/rootfs}}
        export OUTPUT=${{OUTPUT:-$PWD/output}}
        """
    )


def script_host_check() -> str:
    tools = " ".join(HOST_TOOLS)
    return dedent(
        f"""\
        #!/usr/bin/env bash
        set -euo pipefail

        required=({tools})
        missing=()
        for cmd in "${{required[@]}}"; do
          command -v "$cmd" >/dev/null 2>&1 || missing+=("$cmd")
        done

        if (( ${{#missing[@]}} > 0 )); then
          echo "Missing host tools: ${{missing[*]}}"
          exit 1
        fi

        echo "Host check passed"
        """
    )


def script_create_rootfs() -> str:
    return dedent(
        """\
        #!/usr/bin/env bash
        set -euo pipefail
        source "$(dirname "$0")/../config.env"

        sudo mkdir -p "$ROOTFS" "$WORKDIR"
        sudo debootstrap --arch="$ARCH" "$RELEASE" "$ROOTFS" "$MIRROR"
        """
    )


def script_prepare_chroot() -> str:
    return dedent(
        """\
        #!/usr/bin/env bash
        set -euo pipefail
        source "$(dirname "$0")/../config.env"

        sudo mount --bind /dev "$ROOTFS/dev"
        sudo mount -t proc proc "$ROOTFS/proc"
        sudo mount -t sysfs sys "$ROOTFS/sys"

        sudo chroot "$ROOTFS" /bin/bash -c '
          apt-get update
          apt-get install -y linux-image-amd64 grub-pc-bin grub-efi-amd64-bin live-boot systemd-sysv
        '

        sudo umount "$ROOTFS/proc" || true
        sudo umount "$ROOTFS/sys" || true
        sudo umount "$ROOTFS/dev" || true
        """
    )


def script_install_kvm() -> str:
    return dedent(
        """\
        #!/usr/bin/env bash
        set -euo pipefail
        source "$(dirname "$0")/../config.env"

        sudo mount --bind /dev "$ROOTFS/dev"
        sudo mount -t proc proc "$ROOTFS/proc"
        sudo mount -t sysfs sys "$ROOTFS/sys"

        sudo chroot "$ROOTFS" /bin/bash -c '
          apt-get update
          apt-get install -y qemu-kvm libvirt-daemon-system libvirt-clients bridge-utils virtinst ovmf
          systemctl enable libvirtd || true
        '

        sudo umount "$ROOTFS/proc" || true
        sudo umount "$ROOTFS/sys" || true
        sudo umount "$ROOTFS/dev" || true
        """
    )


def script_configure_pam() -> str:
    return dedent(
        """\
        #!/usr/bin/env bash
        set -euo pipefail
        source "$(dirname "$0")/../config.env"

        sudo mount --bind /dev "$ROOTFS/dev"
        sudo mount -t proc proc "$ROOTFS/proc"
        sudo mount -t sysfs sys "$ROOTFS/sys"

        sudo chroot "$ROOTFS" /bin/bash -c '
          apt-get update
          apt-get install -y libpam-runtime libpam-modules libpam-modules-bin libpam0g
          if ! grep -q "pam_faillock.so" /etc/pam.d/common-auth; then
            echo "auth required pam_faillock.so preauth" >> /etc/pam.d/common-auth
            echo "auth [success=1 default=bad] pam_unix.so nullok" >> /etc/pam.d/common-auth
            echo "auth [default=die] pam_faillock.so authfail" >> /etc/pam.d/common-auth
          fi
        '

        sudo umount "$ROOTFS/proc" || true
        sudo umount "$ROOTFS/sys" || true
        sudo umount "$ROOTFS/dev" || true

        echo "PAM configured in rootfs"
        """
    )


def script_finalize_image() -> str:
    return dedent(
        """\
        #!/usr/bin/env bash
        set -euo pipefail
        source "$(dirname "$0")/../config.env"

        mkdir -p "$OUTPUT/iso/live" "$OUTPUT/iso/boot/grub"
        sudo mksquashfs "$ROOTFS" "$OUTPUT/iso/live/filesystem.squashfs" -e boot

        cp "$ROOTFS/boot/vmlinuz"* "$OUTPUT/iso/live/vmlinuz"
        cp "$ROOTFS/boot/initrd.img"* "$OUTPUT/iso/live/initrd"

        cat > "$OUTPUT/iso/boot/grub/grub.cfg" <<EOF
        set timeout=5
        menuentry "Debian LFS-inspired + KVM + PAM" {
          linux /live/vmlinuz boot=live quiet
          initrd /live/initrd
        }
        EOF

        grub-mkrescue -o "$OUTPUT/debian-lfs-kvm-pam.iso" "$OUTPUT/iso"
        echo "ISO generated: $OUTPUT/debian-lfs-kvm-pam.iso"
        """
    )


def init_workspace(output: Path, release: str, arch: str, mirror: str) -> None:
    write(output / "BUILD_PLAN.md", build_plan())
    write(output / "config.env", config_env(release, arch, mirror))
    write(output / "scripts/00_host_check.sh", script_host_check(), executable=True)
    write(output / "scripts/10_create_rootfs.sh", script_create_rootfs(), executable=True)
    write(output / "scripts/20_prepare_chroot.sh", script_prepare_chroot(), executable=True)
    write(output / "scripts/30_install_kvm_stack.sh", script_install_kvm(), executable=True)
    write(output / "scripts/40_configure_pam.sh", script_configure_pam(), executable=True)
    write(output / "scripts/50_finalize_image.sh", script_finalize_image(), executable=True)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, help="Workspace output path")
    parser.add_argument("--release", default="bookworm")
    parser.add_argument("--arch", default="amd64")
    parser.add_argument("--mirror", default="http://deb.debian.org/debian")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    init_workspace(Path(args.output), args.release, args.arch, args.mirror)
    print(f"Generated Debian LFS-inspired + KVM + PAM workspace at {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
