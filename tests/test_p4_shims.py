"""The stand ins for MaixPy modules on the ESP32-P4 boards, with the chip, the
card and the storage played by plain Python"""

import importlib.util
import os
import sys
import pytest

SHIMS = os.path.join(
    os.path.dirname(__file__), os.pardir, "firmware", "esp32p4", "shims"
)


def load(name):
    """A fresh copy of a stand in, not put among the imported modules"""
    spec = importlib.util.spec_from_file_location(
        "p4_shim_" + name, os.path.join(SHIMS, name + ".py")
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class PowerChip:
    """An AXP2101 on the bus"""

    def __init__(self, registers):
        self.registers = registers
        self.silent = False

    def readfrom_mem(self, address, register, count):
        assert (address, count) == (0x34, 1)
        if self.silent:
            raise OSError
        return bytes([self.registers[register]])

    def writeto_mem(self, address, register, value):
        assert address == 0x34
        self.registers[register] = value


@pytest.fixture
def pmu(mocker):
    module = load("pmu")
    mocker.patch.object(module.time, "sleep_ms", create=True)
    return module


def chip(**changes):
    registers = {0x03: 0x4A, 0x00: 0x28, 0x01: 0x20, 0x10: 0x34, 0xA4: 77}
    registers.update({int(k[1:], 16): v for k, v in changes.items()})
    return PowerChip(registers)


def test_pmu_reads(pmu):
    power = pmu.PMUController(chip())
    assert power.battery_present() and power.usb_connected() and power.charging()
    assert power.battery_percent() == 77
    power = pmu.PMUController(chip(r00=0x00, r01=0x40, rA4=0xFF))
    assert not power.battery_present()
    assert not power.usb_connected()
    assert not power.charging()
    assert power.battery_percent() == 100


def test_pmu_is_not_there(pmu):
    silent = chip()
    silent.silent = True
    for bus in (None, silent, chip(r03=0x00)):
        with pytest.raises(OSError):
            pmu.PMUController(bus)


def test_pmu_keeps_the_last_value(pmu):
    bus = chip()
    power = pmu.PMUController(bus)
    assert power.battery_percent() == 77
    bus.silent = True
    assert power.battery_percent() == 77


def test_pmu_power_off(pmu):
    bus = chip()
    pmu.PMUController(bus).enter_sleep_mode()
    assert bus.registers[0x10] == 0x35
    pmu.time.sleep_ms.assert_called_once()


def test_pmu_power_off_without_battery(pmu):
    bus = chip(r00=0x20)
    pmu.PMUController(bus).enter_sleep_mode()
    assert bus.registers[0x10] == 0x34
    pmu.time.sleep_ms.assert_not_called()


@pytest.fixture
def slot(mocker):
    """The SD slot, with restart() giving what is in slot.card.restarts"""
    machine = mocker.MagicMock()
    fake_vfs = mocker.MagicMock()
    mocker.patch.dict(sys.modules, machine=machine, vfs=fake_vfs)
    module = load("sd_slot")
    module.machine = machine
    module.card = machine.SDCard.return_value
    return module


def test_sd_mounts_once(slot):
    slot.card.restart.side_effect = [True, False, False]
    for _ in range(3):
        slot.remount()
    slot.vfs.mount.assert_called_once_with(slot.vfs.VfsFat.return_value, "/sd")
    slot.vfs.umount.assert_not_called()
    slot.machine.SDCard.assert_called_once()


def test_sd_another_card(slot):
    slot.card.restart.side_effect = [True, True]
    slot.remount()
    slot.remount()
    assert slot.vfs.mount.call_count == 2
    slot.vfs.umount.assert_called_once_with("/sd")
    slot.machine.SDCard.assert_called_once()


def test_sd_pulled_and_put_back(slot):
    slot.card.restart.side_effect = [True, OSError, OSError, OSError, True]
    slot.remount()
    with pytest.raises(OSError):
        slot.remount()
    slot.vfs.umount.assert_called_once_with("/sd")
    slot.remount()  # the first call to the card is missed
    assert slot.vfs.mount.call_count == 2
    slot.vfs.umount.assert_called_once()


def test_sd_without_file_system(slot):
    slot.card.restart.side_effect = [True, False]
    slot.vfs.mount.side_effect = OSError
    for _ in range(2):
        with pytest.raises(OSError):
            slot.remount()
    slot.vfs.umount.assert_not_called()


def test_flash_erase(mocker):
    class Storage:
        """Four blocks, the second one empty already"""

        def __init__(self):
            self.blocks = [b"seed", b"\xff" * 4, b"\xff\xff\xffx", b"\x00" * 4]
            self.erased = []

        def ioctl(self, command, number):
            if command == 4:
                return len(self.blocks)
            if command == 5:
                return 4
            assert command == 6
            self.erased.append(number)
            self.blocks[number] = b"\xff" * 4
            return 0

        def readblocks(self, number, buffer):
            buffer[:] = self.blocks[number]

    storage = Storage()
    fake_vfs = mocker.MagicMock()
    mocker.patch.dict(
        sys.modules, vfs=fake_vfs, flashbdev=mocker.MagicMock(bdev=storage)
    )
    feed = mocker.MagicMock()
    load("flash").erase_users_data(feed)
    fake_vfs.umount.assert_called_once_with("/flash")
    assert storage.blocks == [b"\xff" * 4] * 4
    assert storage.erased == [0, 2, 3]
    assert feed.call_count == 4


class Blocks:
    """A partition whose first blocks read as given, None for an error"""

    def __init__(self, *blocks):
        self.blocks = blocks

    def readblocks(self, number, buffer, offset):
        assert offset == 0
        if self.blocks[number] is None:
            raise OSError
        buffer[:] = self.blocks[number][: len(buffer)]


EMPTY = b"\xff" * 32
FILES = b"\x01\x00\x00\x00\xf0\x0f\xff\xf7littlefs" + b"\x2f" * 16


@pytest.mark.parametrize(
    "blocks, fails, made, mounted",
    [
        # what is there mounts, at once or at the next try
        ((FILES, FILES), 0, False, True),
        ((FILES, FILES), 1, False, True),
        # a new board, one wiped, and one that held something else before
        ((EMPTY, EMPTY), 3, True, True),
        ((b"\xe9" * 32, b"\x00" * 32), 3, True, True),
        # files that cannot be read now are left alone
        ((FILES, FILES), 9, False, False),
        ((EMPTY, FILES), 9, False, False),
        ((FILES, EMPTY), 9, False, False),
        ((None, EMPTY), 9, False, False),
        ((EMPTY, None), 9, False, False),
    ],
)
def test_storage_is_only_made_where_there_is_none(mocker, blocks, fails, made, mounted):
    fake_vfs = mocker.MagicMock()
    fake_vfs.mount.side_effect = [OSError] * fails + [None]
    mocker.patch.dict(
        sys.modules, vfs=fake_vfs, flashbdev=mocker.MagicMock(bdev=Blocks(*blocks))
    )
    flash = load("flash")
    flash.mount()
    assert fake_vfs.VfsLfs2.mkfs.called is made
    assert flash.mounted is mounted
