# Frozen Python for the Krux P4 boards.

# MicroPython's flash device and machine modules, and this tree's own start
# up file in place of MicroPython's. No network packages.
freeze("$(PORT_DIR)/modules", ("flashbdev.py", "machine.py"))
freeze("$(BOARD_DIR)/../../frozen")

# Krux itself, with its start up file under its own name, boot. The K210
# build freezes that file as _boot, which here is the file that mounts the
# storage.
package("krux", base_path="$(BOARD_DIR)/../../../../src")
freeze("$(BOARD_DIR)/../../../../src", "boot.py")

# What this board is, and stand ins for two MaixPy modules Krux imports.
freeze("$(BOARD_DIR)", "board.py")
freeze("$(BOARD_DIR)/../../shims")

# embit, the files Krux's K210 build keeps (see the Dockerfile at the top
# of the repo): no Liquid, no SLIP39, no PSBT view, and none of the pure
# Python fall backs for secp256k1 and RIPEMD-160.
package(
    "embit",
    files=(
        "__init__.py",
        "base.py",
        "base58.py",
        "bech32.py",
        "bip32.py",
        "bip39.py",
        "bip85.py",
        "compact.py",
        "descriptor/__init__.py",
        "descriptor/arguments.py",
        "descriptor/base.py",
        "descriptor/checksum.py",
        "descriptor/descriptor.py",
        "descriptor/errors.py",
        "descriptor/miniscript.py",
        "descriptor/taptree.py",
        "ec.py",
        "finalizer.py",
        "hashes.py",
        "misc.py",
        "networks.py",
        "psbt.py",
        "script.py",
        "transaction.py",
        "util/__init__.py",
        "util/secp256k1.py",
        "wordlists/__init__.py",
        "wordlists/base.py",
        "wordlists/bip39.py",
        "wordlists/ubip39.py",
        "wordlists/uslip39.py",
    ),
    base_path="$(BOARD_DIR)/../../../../vendor/embit/src",
    opt=3,
)
