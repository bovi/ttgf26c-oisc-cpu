# FlipJump on two iCEsticks

Board A runs the synthesizable FlipJump CPU and SPI controller. Its FPGA wrapper uploads programs through the CPU's byte loader and captures the one-clock input and output strobes. Board B supplies 8 KiB of writable SPI memory. Each iCE40HX1K board has its own 12 MHz oscillator and USB power.

## 12 MHz qualification

All **292 physical cases passed** on December 3, 2026 with a 12 MHz CPU and 6 MHz SPI clock. B sampled the SPI signals at 96 MHz using its PLL. The run exercised every ordered four-bit GCD input pair, all four half-adder inputs, unaligned and self-modifying code, all 13 SRAM address lines, address wraparound, halt, and restart with retained RAM. The host verified all eight digest bytes of the 2,048-step LFSR program (`54 FE D2 4D 63 F2 80 94`) in 30.142 seconds. Fibonacci(255) returned 226 modulo 256 in 7.840 seconds. Both times exclude upload. [Transcript](../fpga/qualified/12mhz/qualification.log) · [Flashed target and peer images](../fpga/qualified/12mhz/)

The physical test exercises the FPGA memory peer. The ASIC qualification report covers the GF180 layout, timing with a 23LC512 and the measurements still needed on the assembled chip. [ASIC qualification](qualification/12mhz/README.md)

## Wire the SPI bus

On the project harness, A is the left board and B is the right board. The four SPI signals connect matching J2 contacts through one 330 Ω series resistor per signal.

| Signal | J2 contact on both boards | FPGA package pin | Driver |
|---|---|---|---|
| SCK | 1 | 78 | A |
| MOSI | 2 | 79 | A |
| MISO | 3 | 80 | B during reads |
| CS, active low | 4 | 81 | A, with a pull-up on B |

Join the grounds. The assembled harness uses J2.5, J2.11, J1.2 and J3.2. Leave the two boards' 3.3 V rails separate. Connect or disconnect the harness with both boards powered off. The tested bench's idle images leave these SPI lanes free. A's FTDI interface B provides the host UART at 115200 baud, 8N1. [Target constraints](../fpga/target.pcf) · [Peer constraints](../fpga/peer.pcf) · [Full harness assembly drawings](https://github.com/bovi/open-pio/tree/main/fpga/harness/wiring)

## Start the project VM

Run the following on the Linux bench host from the checkout. This project's Susi VM mounts the checkout at `/workspace` and keeps tools and flash backups on its own persistent disk.

```bash
project=$(git rev-parse --show-toplevel)
susi usb devices --json
susi usb list --project "$project" --json
```

Identify both `0403:6010` FTDI devices by their physical USB ports and record their IDs. Attach both to this project while its VM is stopped. For a device registered to another project, record its owner, check that its VM is stopped, then use `susi usb remove --project "$owner" --device "$stick"` before adding it here. For each device that needs attaching, run `susi usb add --project "$project" --device "$stick"` with its recorded ID.

```bash
susi start --project "$project" --wait
susi ssh --project "$project"
```

## Build and identify the boards

Inside a fresh Debian guest, install the tools once. Reconnect to the guest after changing groups.

```bash
sudo apt-get update
sudo apt-get install -y make yosys nextpnr-ice40 fpga-icestorm fpga-icestorm-chipdb usbutils python3
sudo usermod -aG dialout,plugdev "$(id -un)"
```

Run the remaining guest commands in Bash. To flash the exact qualified 12 MHz images, set `images=fpga/qualified/12mhz` instead of the build directory below. For 1 MHz bring-up, use `make -C fpga` and `images=fpga/build`.

```bash
cd /workspace
make -C fpga fast
images=fpga/build/12mhz
lsusb -d 0403:6010
lsusb -t
ls -l /dev/serial/by-path/
```

Map each physical board to its **current guest** bus/device number. FTDI interface A programs flash. Interface B on the same USB device supplies the UART, typically a path ending in `:1.1-port0`. Trace the USB ports or identify one board at a time before flashing. USB device numbers can change on reconnection. On the original bench identification images all five LEDs blink at 4 Hz on A and 1 Hz on B.

```bash
read -rp 'Board A iceprog selector (d:BBB/DDD): ' device_a
read -rp 'Board B iceprog selector (d:BBB/DDD): ' device_b
read -rp 'Board A UART (/dev/serial/by-path/...): ' uart_a
```

## Flash, test and restore

The following block backs up and verifies the first 64 KiB flash sector on each board. Each supplied bitstream fits in that sector and is written at offset zero. The block runs the qualification, restores both original sectors and checks their readback. Keep the printed backup path in case a programmer disconnects during the run.

```bash
(
    set -euo pipefail
    cd /workspace
    [[ $device_a =~ ^d:[0-9]{3}/[0-9]{3}$ && $device_b =~ ^d:[0-9]{3}/[0-9]{3}$ ]]
    [[ $device_a != "$device_b" && -c $uart_a ]]
    for image in "$images"/{target,peer}.bin; do
        [[ -s $image && $(stat -c %s "$image") -le 65536 ]]
    done
    backup=$(mktemp -d "$HOME/icestick-backup.XXXXXX")
    echo "Flash backup directory: $backup"
    save() {
        iceprog -d "$1" -R 65536 "$2" &&
            [[ $(stat -c %s "$2") -eq 65536 ]] &&
            iceprog -d "$1" -c "$2"
    }
    save "$device_a" "$backup/A.bin"
    save "$device_b" "$backup/B.bin"
    restore() {
        local result=$? board device
        for board in A B; do
            if [[ $board == A ]]; then device=$device_a; else device=$device_b; fi
            if ! (iceprog -d "$device" "$backup/$board.bin" &&
                  iceprog -d "$device" -c "$backup/$board.bin"); then
                echo "Restore failed on $board. Backup: $backup/$board.bin" >&2
                result=1
            fi
        done
        exit "$result"
    }
    trap restore EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    iceprog -d "$device_b" "$images/peer.bin"
    iceprog -d "$device_a" "$images/target.bin"
    python3 fpga/qualify.py "$uart_a" | tee "$backup/qualification.log"
)
```

To run a subset, append `--suite smoke`, `--suite directed`, `--suite arithmetic` or `--suite soak` to the Python command before the pipe. If restoration fails, identify the boards again, write each saved sector with `iceprog -d "$device" "$saved_sector"`, then verify it with `iceprog -d "$device" -c "$saved_sector"`. [Qualification runner](../fpga/qualify.py)

After testing, exit the guest and run `susi stop --project "$project"` on the host. Return borrowed devices to their recorded owners with `susi usb remove --project "$project" --device "$stick"` followed by `susi usb add --project "$owner" --device "$stick"`. Check the final assignments with `susi usb devices --json`.
