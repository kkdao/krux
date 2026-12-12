# Runs first on every start. Mounts the board's own storage at /flash,
# which is where Krux keeps its settings and stored mnemonics.
#
# MicroPython's own version of this file mounts at the root, writes a
# boot.py onto a new file system and stops forever at a file system it
# cannot read. This one writes nothing, and makes a new file system when
# the old one does not mount.
import gc
import vfs
from flashbdev import bdev


def _mount():
    try:
        vfs.mount(bdev, "/flash")
        return
    except OSError:
        pass
    vfs.VfsLfs2.mkfs(bdev)
    vfs.mount(bdev, "/flash")


if bdev:
    _mount()

gc.collect()

# Krux runs from the code inside this image and from nowhere else: no
# folder on the board's storage or on an SD card is looked in for code.
#
# Nothing here starts Krux. After this file MicroPython runs "boot.py", and
# it takes the one frozen into the image, which is Krux's own start up file,
# before it looks at any file system.
import sys

sys.path[:] = [".frozen"]

# Krux looks for its settings on the SD card before anything else, so a card
# that is in has to be there by then. Krux asks for it again on every use.
import sd_slot

try:
    sd_slot.remount()
except OSError:
    pass
