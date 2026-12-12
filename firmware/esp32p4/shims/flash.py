# Stands in for MaixPy's flash on the ESP32-P4 boards. It can do two things,
# mount the part that holds Krux's files at /flash and wipe that part.
# Nothing in Krux can read or write the rest, where the firmware is.
import vfs

# False after a start that could not mount storage with files on it
mounted = True


def _has_files(bdev):
    """Whether a littlefs file system was ever made here. Its name is at the
    start of its first two blocks. True also when that cannot be read."""
    start = bytearray(32)
    for number in (0, 1):
        try:
            bdev.readblocks(number, start, 0)
        except OSError:
            return True
        if b"littlefs" in start:
            return True
    return False


def mount():
    """Mounts the storage at /flash. Makes a new file system where there is
    none, on a new board or after a wipe. One that is there but does not
    mount is left as it is: it holds the stored mnemonics."""
    global mounted
    from flashbdev import bdev

    mounted = False
    if not bdev:
        return
    for _ in range(3):
        try:
            vfs.mount(bdev, "/flash")
            mounted = True
            return
        except OSError:
            pass
    if _has_files(bdev):
        return
    vfs.VfsLfs2.mkfs(bdev)
    vfs.mount(bdev, "/flash")
    mounted = True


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
