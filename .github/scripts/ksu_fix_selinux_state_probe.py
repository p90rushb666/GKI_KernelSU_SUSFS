#!/usr/bin/env python3
"""Fix upstream's KSU_COMPAT_HAS_SELINUX_STATE probe for kernels >= 6.4.

compat.mk decides the avc_has_perm() signature by grepping
security/selinux/include/security.h for "struct selinux_state". The struct is
still declared on 6.4+ trees, but avc_has_perm() no longer takes it, so the
probe yields a true positive and the call gains a bogus first argument:

    perm.c:50: error: too many arguments to function call, expected 5, have 6

Rewrite the probe to also require the kernel to be older than 6.4. When a
vendor tree backports the struct *and* the old signature below 6.4, behaviour
is unchanged.

Usage: python3 ksu_fix_selinux_state_probe.py --src <SukiSU-Ultra checkout>
"""

from __future__ import annotations

import argparse
import pathlib
import sys

OLD = '''ifeq ($(shell grep -q "struct selinux_state " $(srctree)/security/selinux/include/security.h; echo $$?),0)
CFLAGS_core/init.o += -DKSU_COMPAT_HAS_SELINUX_STATE
endif
'''

NEW = '''# avc_has_perm() lost its struct selinux_state argument in 6.4 while the struct
# itself stayed declared, so the symbol probe alone is a false positive there.
ifeq ($(shell grep -q "struct selinux_state " $(srctree)/security/selinux/include/security.h; echo $$?),0)
ifeq ($(shell [ $(VERSION) -lt 6 ] || { [ $(VERSION) -eq 6 ] && [ $(PATCHLEVEL) -lt 4 ]; } && echo yes),yes)
CFLAGS_core/init.o += -DKSU_COMPAT_HAS_SELINUX_STATE
endif
endif
'''

MARK = "avc_has_perm() lost its struct selinux_state"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    a = ap.parse_args()
    p = pathlib.Path(a.src) / "kernel" / "kbuild-config" / "compat.mk"
    if not p.is_file():
        print(f"ERROR: missing {p}")
        return 1
    t = p.read_text(encoding="utf-8", newline="")
    if MARK in t:
        print(f"{p.name}: already patched")
        return 0
    if OLD not in t:
        print("ERROR: probe block not found — upstream layout changed")
        return 1
    t = t.replace(OLD, NEW, 1)
    p.write_text(t, encoding="utf-8", newline="")
    print(f"{p.name}: selinux_state probe is now version aware")
    return 0


if __name__ == "__main__":
    sys.exit(main())
