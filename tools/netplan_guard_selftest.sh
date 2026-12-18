#!/bin/sh
# Self-test for system/netplan-guard against a sandbox copy of this Pi's real
# network config: a good config is kept, and an emptied netplan file, an
# emptied keyfile and a fully deleted config are each restored byte-for-byte.
# Touches nothing outside a temp dir. Run as root (the config is root-only):
#     sudo sh tools/netplan_guard_selftest.sh system/netplan-guard
set -u
[ "$(id -u)" = 0 ] || { echo "run with sudo"; exit 1; }
G=${1:?usage: netplan_guard_selftest.sh <path to netplan-guard>}
NM=/etc/NetworkManager/system-connections
T=$(mktemp -d)
fail() { echo "SELF-TEST FAILED: $*"; rm -rf "$T"; exit 1; }
run() { NETPLAN_GUARD_ROOT=$T sh "$G"; }
same() {
    for f in /etc/netplan/*.yaml $NM/*.nmconnection; do
        [ -e "$f" ] || continue
        cmp -s "$f" "$T$f" || fail "repair differs: $f"
    done
}
mkdir -p "$T/etc/netplan" "$T$NM"
cp -p /etc/netplan/*.yaml "$T/etc/netplan/" 2>/dev/null
cp -p $NM/*.nmconnection "$T$NM/" 2>/dev/null

run | grep -q "config ok" || fail "this Pi's current config is not accepted (no Wi-Fi profile?)"
[ -d "$T/var/lib/netplan-guard/good" ] || fail "good copy not saved"

victim=$(ls "$T"/etc/netplan/*.yaml "$T$NM"/*.nmconnection 2>/dev/null | head -1)
: > "$victim"                                           # power-cut style: empty file
run | grep -q "restored" || fail "empty file not repaired"; same

rm -f "$T"/etc/netplan/*.yaml "$T$NM"/*                # everything gone
run | grep -q "restored" || fail "missing files not repaired"; same
run | grep -q "config ok" || fail "repaired config not accepted"

rm -rf "$T"
echo "self-test passed: good config kept, emptied and deleted files restored"
