#!/usr/bin/env bash
# Prepare the G7e local-NVMe spill mount the way the November 23 London runs had it:
# an XFS instance-store disk at /mnt/datasets, spilling to /mnt/datasets/spill, with
# /opt/dlami/nvme -> /mnt/datasets so the guide YAML's /opt/dlami/nvme/spill resolves
# to the same path recorded in the saved provenance.
#
#   sudo bash bench/g7e-ee5c1d40/scripts/setup_nvme_spill.sh /dev/nvme1n1
#
# Safe to rerun. It formats only a whole EC2 instance-store disk with no filesystem
# or partition signature; it never reformats an existing filesystem. Instance storage
# is wiped when the instance stops, so run this again after every stop/start.
set -euo pipefail

device=${1:?usage: setup_nvme_spill.sh <instance-store device, e.g. /dev/nvme1n1>}
mount_point=${MOUNT_POINT:-/mnt/datasets}
alias_path=/opt/dlami/nvme
owner=${SUDO_USER:-$(id -un)}

[[ $EUID -eq 0 ]] || { echo "run as root (sudo)" >&2; exit 2; }
[[ -b $device ]] || { echo "$device is not a block device" >&2; exit 2; }
[[ $(lsblk -dno TYPE "$device") == disk ]] || { echo "$device is not a whole disk" >&2; exit 2; }
model=$(lsblk -dno MODEL "$device" | sed 's/[[:space:]]*$//')
[[ $model == "Amazon EC2 NVMe Instance Storage" ]] ||
    { echo "$device is '$model', not EC2 NVMe instance storage" >&2; exit 2; }

current=$(findmnt -no TARGET --source "$device" || true)
if [[ -n $current && $current != "$mount_point" ]]; then
    echo "$device is already mounted at $current; refusing to move it" >&2
    exit 2
fi
if [[ -z $current ]]; then
    fstype=$(blkid -o value -s TYPE "$device" || true)
    if [[ -z $fstype ]]; then
        if [[ -n $(wipefs -n "$device") || -n $(lsblk -no NAME "$device" | tail -n +2) ]]; then
            echo "$device has partitions or signatures; refusing to format" >&2
            exit 2
        fi
        echo "Formatting blank $device as XFS"
        mkfs.xfs -q "$device"
    elif [[ $fstype != xfs ]]; then
        echo "$device already holds $fstype; refusing to format" >&2
        exit 2
    fi
    mkdir -p "$mount_point"
    mount -o noatime "$device" "$mount_point"
fi

# The benchmark user owns the dedicated disk: spill/ and pinned-inputs/ live here.
chown "$owner" "$mount_point"
install -d -o "$owner" "$mount_point/spill" "$mount_point/pinned-inputs"
mkdir -p "$(dirname "$alias_path")"
if [[ -e $alias_path && ! -L $alias_path ]]; then
    echo "$alias_path exists and is not a symlink; leaving it alone" >&2
    exit 2
fi
ln -sfn "$mount_point" "$alias_path"

findmnt -no SOURCE,TARGET,FSTYPE,OPTIONS "$mount_point"
echo "spill: $(readlink -f "$alias_path/spill") ($(df -h --output=avail "$mount_point" | tail -1 | tr -d ' ') free)"
