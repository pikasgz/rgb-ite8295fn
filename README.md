# ITE8295FN RGB

A Linux command-line controller for the RGB lighting on the MSI Radeon RX 5700 XT Gaming X. It uses the AMDGPU OEM I²C adapter and the MSI GPU register protocol.

The implementation is based on the working register interface verified on one MSI RX 5700 XT Gaming X:
- PCI ID: `1002:731f`; subsystem ID: `1462:3816`.
- AMDGPU adapter name: `AMDGPU DM i2c OEM bus`.
- I²C address: `0x68`.
- SMBus Read Byte Data / Write Byte Data.
- Static mode: register `0x22 = 0x13`; RGB channels: `0x30`, `0x31`, `0x32`.
- Rainbow mode: register `0x22 = 0x08`.
- Brightness: `0x36`; speed: `0x38`.

This protocol is derived from OpenRGB's legacy MSI GPU controller and has been exercised on the target card. Other MSI GPUs are not supported or implied to be compatible.

## Requirements

- Linux kernel 6.15 or newer.
- AMDGPU driver and its OEM I²C adapter.
- The exact MSI RX 5700 XT Gaming X PCI/subsystem IDs above.
- Python 3, systemd, APT, and the `i2c-dev` kernel interface.
- Root privileges for hardware access (the command wrapper invokes sudo when needed).

## Installation

Clone the repository and run:

```bash
git clone https://github.com/pikasgz/rgb-ite8295fn.git
cd rgb-ite8295fn
sudo ./install.sh
```

The installer checks the kernel version, installs `python3` and `i2c-tools` if missing, and installs/enables the systemd service. The default mode is the controller's native Rainbow effect.

## Usage

```bash
rgb-ite8295fn red
rgb-ite8295fn '#FF8000'
rgb-ite8295fn FF8000
rgb-ite8295fn blue
rgb-ite8295fn rainbow
rgb-ite8295fn breathing cyan
rgb-ite8295fn strobe
rgb-ite8295fn off
rgb-ite8295fn status
rgb-ite8295fn brightness
rgb-ite8295fn brightness 37
rgb-ite8295fn brightness 100
```

Named colors: `red`, `green`, `blue`, `yellow`, `cyan`, `magenta`, `purple`, `orange`, `pink`, `white`, `warmwhite`, and `off`. Custom HEX colors use six hexadecimal digits (`RRGGBB`). The leading `#` is optional; omit it to avoid shell quoting, for example `rgb-ite8295fn FF8000`.

Effects:
- `rainbow`: uses the controller's native Rainbow mode.
- `breathing <color>`: selects the GPU's native Breathing mode. A named or HEX color is required; brightness is set to 100% and hardware speed to medium. The GPU firmware handles the animation without a software brightness loop.
- `strobe`: flashes white at 100% brightness, alternating fully on and off every 100 ms.
- `brightness`: reads the current hardware brightness; `brightness <0-100>` sets it in 1% register increments. Static colors use the requested value; native breathing uses 100%, while strobe alternates 100% and 0%. Actual optical granularity may be quantized by the GPU firmware.
- `--speed`: optional software update interval from 0.02 to 2 seconds for strobe. Rainbow and breathing are hardware-driven.

Static colors and effects are reapplied by the systemd service. Settings, including the requested brightness, are stored in `/etc/rgb-ite8295fn.conf`.

## Service

```bash
systemctl status rgb-ite8295fn.service
journalctl -u rgb-ite8295fn.service -f
sudo systemctl restart rgb-ite8295fn.service
```

## Uninstallation

```bash
sudo ./uninstall.sh
```

The uninstaller removes only this project's application, command wrapper, service, and configuration. It does not remove system packages or the kernel's `i2c-dev` module.

## Safety and limitations

- The application verifies the exact GPU IDs, the `amdgpu` driver, kernel version, and OEM adapter before accessing the controller.
- It uses only SMBus byte-data operations at the documented registers. It does not scan the I²C bus.
- It never writes the controller Save register (`0x3F`); software settings are reapplied by systemd.
- The register protocol was derived from OpenRGB's legacy MSI GPU implementation. The exact target card has been verified for Rainbow and static red. Native Breathing (mode register `0x04`), strobe, and reboot persistence still require on-card testing.
- Uninstalling does not itself change the current hardware lighting mode.
