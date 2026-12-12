# Stands in for MaixPy's flash on the ESP32-P4 boards. It can do one thing,
# wipe the part that holds Krux's files. Nothing in Krux can read or write
# the rest, where the firmware is.
import vfs


def erase_users_data(feed):
    """Wipes everything stored at /flash, the stored mnemonics and the
    settings. The board has to restart after it: the start up file makes a
    new file system. feed is called along the way for the watchdog."""
    from flashbdev import bdev

    try:
        # so that nothing writes to it any more
        vfs.umount("/flash")
    except OSError:
        pass
    size = bdev.ioctl(5, 0)
    empty = b"\xff" * size
    block = bytearray(size)
    for number in range(bdev.ioctl(4, 0)):
        feed()
        bdev.readblocks(number, block)
        if block != empty:
            bdev.ioctl(6, number)
