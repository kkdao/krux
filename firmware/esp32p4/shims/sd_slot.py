# The SD card slot of the ESP32-P4 boards, at /sd. In place of MaixPy's
# SDCard.remount().
import vfs

_card = None
_mounted = False


def _drop():
    global _mounted
    if _mounted:
        _mounted = False
        vfs.umount("/sd")


def remount():
    """Makes /sd the card that is in the slot now. Raises OSError with no
    card, or one that has no FAT file system. Quick when nothing changed."""
    global _card, _mounted
    if _card is None:
        from machine import SDCard

        # One object for as long as Krux runs. restart() closes the slot and
        # opens it again by itself.
        _card = SDCard()
    try:
        started = _card.restart()
    except OSError:
        # some cards miss the first call after they get their power
        try:
            started = _card.restart()
        except OSError:
            _drop()
            raise
    if started:
        _drop()
    if not _mounted:
        vfs.mount(vfs.VfsFat(_card), "/sd")
        _mounted = True
