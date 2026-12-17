#!/usr/bin/env python3
"""RGB control for the MSI RX 5700 XT Gaming X through AMDGPU OEM I2C."""

import argparse
from contextlib import nullcontext
import colorsys
import ctypes
import errno
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import time

CONFIG = Path("/etc/ite8295fn-rgb.conf")
SERVICE = "ite8295fn-rgb.service"
PCI_VENDOR = "0x1002"
PCI_DEVICE = "0x731f"
PCI_SUBSYSTEM_VENDOR = "0x1462"
PCI_SUBSYSTEM_DEVICE = "0x3816"
I2C_ADDRESS = 0x68
OEM_ADAPTER_NAME = "AMDGPU DM i2c OEM bus"

REG_MODE = 0x22
REG_UPDATE = 0x26
REG_RGB2 = (0x27, 0x28, 0x29)
REG_RGB3 = (0x2A, 0x2B, 0x2C)
REG_BRIGHTNESS = 0x36
REG_SPEED = 0x38
REG_RGB1 = (0x30, 0x31, 0x32)
MODE_RAINBOW = 0x08
MODE_BREATHING = 0x04
MODE_STATIC = 0x13
SPEED_MEDIUM = 0x02

COLORS = {
    "red": "FF0000", "green": "00FF00", "blue": "0000FF",
    "yellow": "FFFF00", "cyan": "00FFFF", "magenta": "FF00FF",
    "purple": "8000FF", "orange": "FF8000", "pink": "FF69B4",
    "white": "FFFFFF", "warmwhite": "FFD580", "off": "000000",
}
EFFECTS = ("rainbow", "breathing", "strobe")
DEFAULT_SPEED = 0.08
EFFECT_SPEEDS = {"strobe": 0.1}
CONFIG_DEFAULTS = {"MODE": "rainbow", "COLOR": "8000FF", "SPEED": "0.08", "BRIGHTNESS": "keep"}


class SMBusData(ctypes.Union):
    _fields_ = [("byte", ctypes.c_uint8), ("word", ctypes.c_uint16),
                ("block", ctypes.c_uint8 * 34)]


class SMBusIoctlData(ctypes.Structure):
    _fields_ = [("read_write", ctypes.c_uint8), ("command", ctypes.c_uint8),
                ("size", ctypes.c_uint32), ("data", ctypes.POINTER(SMBusData))]


LIBC = ctypes.CDLL(None, use_errno=True)
LIBC.ioctl.restype = ctypes.c_int
I2C_SLAVE = 0x0703
I2C_SMBUS = 0x0720
I2C_SMBUS_READ = 1
I2C_SMBUS_WRITE = 0
I2C_SMBUS_BYTE_DATA = 2


def ioctl(fd, request, argument):
    result = LIBC.ioctl(fd, request, argument)
    if result < 0:
        code = ctypes.get_errno()
        raise OSError(code, os.strerror(code))
    return result


def parse_color(value):
    original = value
    value = COLORS.get(value.lower(), value.lstrip("#").upper())
    if not re.fullmatch(r"[0-9A-F]{6}", value):
        raise ValueError(f"Unknown color or invalid HEX value: {original}")
    return tuple(bytes.fromhex(value))


def color_hex(rgb):
    return "".join(f"{channel:02X}" for channel in rgb)


def validate_brightness(value):
    if value == "keep":
        return None
    try:
        brightness = int(value)
    except (TypeError, ValueError) as error:
        raise ValueError("Brightness must be an integer from 0 to 100") from error
    if not 0 <= brightness <= 100:
        raise ValueError("Brightness must be between 0 and 100")
    return brightness


def read_config():
    values = CONFIG_DEFAULTS.copy()
    try:
        for line in CONFIG.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                key, value = line.split("=", 1)
                if key in values:
                    values[key] = value.strip()
    except FileNotFoundError:
        pass
    if values["MODE"] not in (*EFFECTS, "static", "off"):
        values["MODE"] = "rainbow"
    return values


def write_config(mode, color="8000FF", speed=0.08, brightness=None):
    if mode not in (*EFFECTS, "static", "off"):
        raise ValueError(f"Unsupported mode: {mode}")
    if not math.isfinite(speed) or not 0.02 <= speed <= 2:
        raise ValueError("Speed must be between 0.02 and 2 seconds")
    if brightness is None:
        brightness = read_config()["BRIGHTNESS"]
    validate_brightness(brightness)
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    temporary = CONFIG.with_suffix(".conf.tmp")
    temporary.write_text(f"MODE={mode}\nCOLOR={color}\nSPEED={speed:.4f}\nBRIGHTNESS={brightness}\n", encoding="utf-8")
    os.chmod(temporary, 0o644)
    os.replace(temporary, CONFIG)


def find_gpu():
    root = Path("/sys/bus/pci/devices")
    if not root.exists():
        raise RuntimeError("PCI sysfs is unavailable")
    for device in root.iterdir():
        try:
            values = {
                name: (device / name).read_text().strip().lower()
                for name in ("vendor", "device", "subsystem_vendor", "subsystem_device")
            }
        except OSError:
            continue
        if (values["vendor"], values["device"], values["subsystem_vendor"],
                values["subsystem_device"]) == (
                PCI_VENDOR, PCI_DEVICE, PCI_SUBSYSTEM_VENDOR, PCI_SUBSYSTEM_DEVICE):
            driver = device / "driver"
            if not driver.exists() or driver.resolve().name != "amdgpu":
                raise RuntimeError("Target GPU is not bound to the amdgpu driver")
            return device.name
    raise RuntimeError("MSI RX 5700 XT Gaming X (1002:731f, 1462:3816) was not found")


def find_oem_bus():
    adapters = Path("/sys/bus/i2c/devices")
    if not adapters.exists():
        raise RuntimeError("I2C sysfs adapters are unavailable")
    matches = []
    for entry in adapters.glob("i2c-*"):
        name_file = entry / "name"
        try:
            name = name_file.read_text().strip()
        except OSError:
            continue
        if name == OEM_ADAPTER_NAME:
            match = re.fullmatch(r"i2c-(\d+)", entry.name)
            if match:
                matches.append((int(match.group(1)), name))
    if len(matches) != 1:
        raise RuntimeError(
            f"Expected exactly one '{OEM_ADAPTER_NAME}' adapter; found {len(matches)}"
        )
    return matches[0][0]


def check_kernel():
    release = os.uname().release
    match = re.match(r"(\d+)\.(\d+)", release)
    if not match or tuple(map(int, match.groups())) < (6, 15):
        raise RuntimeError(f"Linux kernel 6.15 or newer is required (running {release})")


class GPUController:
    def __init__(self, bus=None, address=I2C_ADDRESS):
        check_kernel()
        self.gpu = find_gpu()
        detected_bus = find_oem_bus()
        if bus is not None and bus != detected_bus:
            raise RuntimeError(
                f"I2C bus {bus} is not the detected AMDGPU OEM adapter (i2c-{detected_bus})"
            )
        self.bus = detected_bus
        self.address = address
        self.path = f"/dev/i2c-{self.bus}"
        self.fd = os.open(self.path, os.O_RDWR | os.O_CLOEXEC)
        try:
            ioctl(self.fd, I2C_SLAVE, ctypes.c_ulong(self.address))
        except Exception:
            os.close(self.fd)
            raise

    def close(self):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def read(self, register):
        data = SMBusData()
        request = SMBusIoctlData(
            I2C_SMBUS_READ, register, I2C_SMBUS_BYTE_DATA, ctypes.pointer(data)
        )
        ioctl(self.fd, I2C_SMBUS, ctypes.byref(request))
        return int(data.byte)

    def write(self, register, value):
        if not 0 <= register <= 0xFF or not 0 <= value <= 0xFF:
            raise ValueError("I2C register and value must be bytes")
        data = SMBusData()
        data.byte = value
        request = SMBusIoctlData(
            I2C_SMBUS_WRITE, register, I2C_SMBUS_BYTE_DATA, ctypes.pointer(data)
        )
        ioctl(self.fd, I2C_SMBUS, ctypes.byref(request))

    def write_rgb(self, rgb):
        self.write(REG_UPDATE, 0x00)
        for register, value in zip(REG_RGB1, rgb):
            self.write(register, value)

    def set_static(self, rgb, brightness=None):
        if brightness is None:
            brightness = self.read(REG_BRIGHTNESS)
        self.write_rgb(rgb)
        self.write(REG_BRIGHTNESS, brightness)
        self.write(REG_MODE, MODE_STATIC)

    def set_rainbow(self):
        self.write(REG_MODE, MODE_RAINBOW)

    def set_breathing(self, rgb):
        self.write_rgb(rgb)
        self.write(REG_BRIGHTNESS, 100)
        self.write(REG_SPEED, SPEED_MEDIUM)
        self.write(REG_MODE, MODE_BREATHING)


def systemctl(*args, check=True):
    return subprocess.run(["systemctl", *args], check=check).returncode


def apply_mode(mode, color, frame, speed, initialize=False, controller=None):
    connection = GPUController() if controller is None else nullcontext(controller)
    with connection as controller:
        if mode == "rainbow":
            controller.set_rainbow()
        elif mode == "static":
            controller.set_static(color)
        elif mode == "off":
            controller.set_static((0, 0, 0))
        elif mode == "breathing":
            controller.set_breathing(color)
        elif mode == "strobe":
            if initialize:
                controller.set_static((255, 255, 255), brightness=100)
            else:
                controller.write(REG_BRIGHTNESS, 100 if frame % 2 == 0 else 0)


def daemon():
    frame = 0
    last_mode = None
    last_brightness = None
    next_frame_at = time.monotonic()
    with GPUController() as controller:
        while True:
            config = read_config()
            mode = config["MODE"].lower()
            if mode not in (*EFFECTS, "static", "off"):
                raise RuntimeError(f"Invalid MODE in {CONFIG}: {mode}")
            color = parse_color(config["COLOR"])
            speed = float(config["SPEED"])
            brightness = validate_brightness(config["BRIGHTNESS"])
            brightness_changed = brightness is not None and brightness != last_brightness
            if brightness_changed and mode not in ("breathing", "strobe"):
                controller.write(REG_BRIGHTNESS, brightness)
            if brightness_changed:
                last_brightness = brightness
            if not math.isfinite(speed) or not 0.02 <= speed <= 2:
                raise RuntimeError(f"Invalid SPEED in {CONFIG}: {speed}")
            if mode in ("rainbow", "breathing", "static", "off"):
                if mode != last_mode:
                    frame = 0
                    apply_mode(mode, color, frame, speed, controller=controller)
                    last_mode = mode
                next_frame_at = time.monotonic()
                time.sleep(0.5)
                continue
            if mode == "strobe":
                entering = mode != last_mode
                if entering:
                    frame = 0
                    next_frame_at = time.monotonic()
                apply_mode(mode, color, frame, speed, initialize=entering, controller=controller)
                last_mode = mode
                frame += 1
            if mode in EFFECT_SPEEDS:
                next_frame_at += speed
                delay = next_frame_at - time.monotonic()
                if delay > 0:
                    time.sleep(delay)
                else:
                    next_frame_at = time.monotonic()


def main():
    parser = argparse.ArgumentParser(description="MSI RX 5700 XT Gaming X RGB controller")
    parser.add_argument("mode", nargs="?", help="color, effect, status, off, or brightness")
    parser.add_argument("color", nargs="?")
    parser.add_argument("--speed", type=float, default=None)
    parser.add_argument("--daemon", action="store_true")
    args = parser.parse_args()
    try:
        if args.daemon:
            return daemon()
        if not args.mode:
            parser.print_help()
            print("\nColors: " + ", ".join(COLORS))
            print("Effects: " + ", ".join(EFFECTS))
            print("Brightness: brightness [0-100]")
            return 0
        mode = args.mode.lower()
        speed = args.speed if args.speed is not None else EFFECT_SPEEDS.get(mode, DEFAULT_SPEED)
        if mode == "brightness":
            with GPUController() as controller:
                current = controller.read(REG_BRIGHTNESS)
                if args.color is None:
                    print(f"Brightness: {current}%")
                    return 0
                requested = validate_brightness(args.color)
                config = read_config()
                active_mode = config["MODE"].lower()
                write_config(active_mode, config["COLOR"], float(config["SPEED"]), requested)
            systemctl("restart", SERVICE)
            print(f"Brightness set to {requested}%")
            return 0
        if mode == "status":
            config = read_config()
            active = subprocess.run(
                ["systemctl", "is-active", SERVICE], capture_output=True, text=True
            ).stdout.strip()
            print(
                f"Service: {active}; mode: {config['MODE']}; "
                f"color: #{config['COLOR']}; speed: {config['SPEED']} s; "
                f"brightness: {config['BRIGHTNESS']}"
            )
            return 0
        if mode == "off":
            write_config("off", speed=speed)
            systemctl("restart", SERVICE)
            print("Lighting turned off.")
            return 0
        if mode in EFFECTS:
            if mode in ("rainbow", "strobe") and args.color:
                raise ValueError(f"{mode} does not accept a color")
            if mode == "breathing" and not args.color:
                raise ValueError("breathing requires a color, e.g. 'breathing cyan'")
            color = parse_color(args.color) if args.color else parse_color("purple")
            brightness_setting = 100 if mode in ("breathing", "strobe") else None
            write_config(mode, color_hex(color), speed, brightness_setting)
            systemctl("restart", SERVICE)
            print(f"Effect started: {mode}")
            return 0
        if args.color:
            raise ValueError("Static color mode accepts only one argument")
        color = parse_color(mode)
        write_config("static", color_hex(color), speed)
        systemctl("restart", SERVICE)
        print(f"Color applied: #{color_hex(color)}")
        return 0
    except (ValueError, OSError, RuntimeError, subprocess.CalledProcessError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
