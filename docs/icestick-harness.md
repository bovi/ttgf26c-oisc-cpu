# Reusing the two-iCEstick FPGA harness

This bench connects two Lattice iCEstick boards (iCE40HX1K, TQ144 package) with 20 bidirectional 3.3 V digital signals. Use **A** for the design under test and **B** for a peer that supplies stimulus, returns data or observes the pins. Each board has its own USB power, flash programmer, host UART and 12 MHz oscillator. You can use your own RTL on either board. The wiring assigns no protocol or direction to a lane.

## FlipJump hardware result, 2026-12-03

The initial eight program runs used the CPU and SPI controller from ASIC commit `5ffa36c`. Board A clocked the CPU at 1 MHz and used its existing byte loader for every upload. Board B served 8 KiB of writable RAM over 500 kHz SPI on J2.1–4. The host checked each loader acknowledgment, the number of input and output strobes, the output bits and halt through A's UART.

| Program | Physical result |
|---|---|
| Half-adder | Inputs 00, 01, 10, 11 produced (sum, carry) of (0,0), (1,0), (1,0), (0,1). |
| Self-modifying branch | Loaded all 8,192 bytes. An unaligned instruction modified its own jump, and a later jump operand wrapped from the last byte of RAM to the first. Output was 1, 0, 1. |
| Four-bit GCD | Inputs (12,9), (0,15), (13,8) produced 3, 15, 1 respectively, each in four bits, least significant first. |

The project VM used Yosys 0.52 and nextpnr-ice40 0.7, seed 1. A used 668 of 1,280 logic cells. B used 158 logic cells and all 16 block RAMs. Both images were 32,220 bytes. The SHA-256 hashes of the programmed images were `1ae73473cf5fba86c2c939fca4bb6c4ea19bb7ec1b508671c252cddaeeb21ae2` (A) and `657f3705c4ac3b57e3c6cb5838f98cd99ff854651d1a1d1e0dc75f88208ddc6b` (B).

Both original 64 KiB flash sectors passed readback comparison after restoration. Their UART identification patterns also returned to 4 Hz on A and 1 Hz on B. The raw qualification log, programmer logs and backups are in `/home/susi/flipjump-bench.xK4uTc/` in this project's VM.

### Sustained execution

The expanded suite passed **292 of 292 physical runs** on 2026-12-03. The full run took 15 minutes 40 seconds including program uploads and host polling. It covered all 256 ordered four-bit GCD input pairs, all four half-adder cases, the original wraparound branch and 25 directed programs or boot cases. Those 25 also passed pin-level RTL and functional gate-level simulation. One boot reused the preceding run's modified RAM with no reload.

The Fibonacci program returned the expected low byte for inputs 0, 1, 13, 64 and 255. The longest, F(255), halted after **94.159 seconds** with output `0xe2` (226).

The same two FPGA images ran a 16-bit Galois LFSR for **361.735 seconds** from a single upload, without a reset. The program executed 2,048 state updates and emitted a digest after every 256. The host observed every output strobe through the event counter, checked each of the 64 output bits against an independent Python reference, and detected the final halt. The eight observed bytes were `54 FE D2 4D 63 F2 80 94`. The upstream interpreter counted 822,088 FlipJump instructions for this image. The timing is measured from the host's run acknowledgment to detection of halt, excluding upload.

The [qualification transcript](../fpga/qualified/qualification.log) records each case and all eight checkpoints. The [target](../fpga/qualified/target.bin) and [peer](../fpga/qualified/peer.bin) bitstreams are the images used for this run. The persistent VM retains its copy, flash logs and verified original sectors in `/home/susi/flipjump-extended.MIKeZF/`. Both original sectors matched after restoration and both boards passed the 4 Hz / 1 Hz identification check.

## Run FlipJump in this project's Susi VM

The repository's `susi.yml` selects a dedicated Debian VM. Its persistent disk holds the FPGA tools and flash backups. Susi mounts this checkout at `/workspace` on each start, so edits and build products are visible to both host and guest.

### Assign the two USB bridges

Run these commands in **Bash on the bench host** from the FlipJump repository. Open PIO normally holds the two USB registrations. Use its project path only to transfer the registrations. Check that its VM is stopped and the two port-bound devices are connected. A running owner may be using the bench.

```bash
project=$(git rev-parse --show-toplevel)
susi list
read -rp 'Path of the project holding the two USB registrations: ' owner
susi status --project "$owner"
susi usb list --project "$owner" --json
susi usb list --project "$project" --json
```

The bench devices have vendor/product ID `0403:6010` and host bus 1 ports `2.2` and `2.4`. Copy the two corresponding registration IDs from the owner’s USB list. With both VMs stopped, move the two devices through Susi. This updates the USB entries in both projects' `susi.yml` files.

```bash
read -rp 'First and second USB registration IDs, space separated: ' -a sticks
move_stick() {
    susi usb remove --project "$1" --device "$3" &&
        susi usb add --project "$2" --device "$3"
}
move_stick "$owner" "$project" "${sticks[0]}" &&
    move_stick "$owner" "$project" "${sticks[1]}"
susi usb list --project "$project" --json
```

When both devices are assigned to this project, start its VM. If a transfer was interrupted, list both projects' registrations, finish the transfer of each missing device, or add it back to its original owner. Keep the host shell and its variables available for returning the devices.

```bash
susi start --project "$project" --wait
susi ssh --project "$project"
```

### Build and identify the boards

For a fresh guest, install the Debian tools once. Reconnect with `susi ssh --project "$project"` after adding the guest user to the groups.

```bash
sudo apt-get update
sudo apt-get install -y --no-install-recommends make yosys nextpnr-ice40 fpga-icestorm fpga-icestorm-chipdb usbutils python3
sudo usermod -aG dialout,plugdev "$(id -un)"
exit
```

In the project guest, build the target and SPI memory peer, then inspect the guest USB topology.

```bash
cd /workspace
make -C fpga
lsusb -d 0403:6010
lsusb -t
ls -l /dev/serial/by-path/
```

Identify A (left, CPU) and B (right, memory) before assigning their selectors. The original identification images blink all five LEDs at 4 Hz on A and 1 Hz on B. Follow the mapping procedure under [Connect, identify and program](#connect-identify-and-program). Enter the current guest `iceprog` selectors and A's UART by-path name below. The selector uses `d:BBB/DDD` from `lsusb`, and the UART is the same physical device's interface B, ending in `:1.1-port0`.

```bash
read -rp 'A iceprog selector: ' device_a
read -rp 'B iceprog selector: ' device_b
read -rp 'A UART full path: ' uart_a
```

### Back up, program, qualify and restore

Use the same guest shell. The following Bash block checks that both new images fit in the first 64 KiB sector and verifies a fresh backup of each original sector. After either programming starts or the tests finish, it attempts to restore and compare both originals on exit. The persistent backup directory also contains the qualification output.

```bash
(
    set -euo pipefail
    cd /workspace
    [[ -n $device_a && -n $device_b && $device_a != "$device_b" && -c $uart_a ]]
    for image in fpga/build/{target,peer}.bin; do
        [[ -s $image && $(stat -c %s "$image") -le 65536 ]]
    done
    backup=$(mktemp -d "$HOME/icestick-backup.XXXXXX")
    echo "Flash backups: $backup"
    save() {
        iceprog -d "$1" -R 65536 "$2" &&
            [[ $(stat -c %s "$2") -eq 65536 ]] &&
            iceprog -d "$1" -c "$2"
    }
    save "$device_a" "$backup/A.bin"
    save "$device_b" "$backup/B.bin"
    restore() {
        result=$?
        for board in A B; do
            if [[ $board == A ]]; then device=$device_a; else device=$device_b; fi
            if ! (iceprog -d "$device" "$backup/$board.bin" &&
                  iceprog -d "$device" -c "$backup/$board.bin"); then
                echo "Restore failed on $board; original sector is $backup/$board.bin" >&2
                result=1
            fi
        done
        exit "$result"
    }
    trap restore EXIT
    iceprog -d "$device_b" fpga/build/peer.bin
    iceprog -d "$device_a" fpga/build/target.bin
    python3 fpga/qualify.py "$uart_a" | tee "$backup/qualification.log"
)
```

The default `all` suite runs 292 cases. Each case starts from reset and checks the program's halt, input consumption and output. The RAM-retention test deliberately skips the second upload. The stability program runs continuously from a single upload. The host checks every output bit against a software reference and fails on a skipped output count, wrong value or stalled program. Run the cases on the physical bench as above, or select a subset with `python3 fpga/qualify.py "$uart_a" --suite NAME`.

| Suite | Coverage |
|---|---|
| `smoke` | Eight original half-adder, branch and GCD runs. |
| `directed` | 25 cases covering all eight fetch alignments, 16 jump-bit patches, all 13 byte-address lines, both SRAM wraparound operands across the combined smoke and directed suites, input timing, both halt rules and reset with retained RAM. |
| `soak` | One uninterrupted run of a 16-bit Galois LFSR. It advances 2,048 times and emits an eight-bit state digest after every 256 advances. Allow about six minutes. |
| `arithmetic` | Fibonacci modulo 256 for five inputs including 255, plus every pair of unsigned four-bit GCD inputs. The combined `all` suite counts the three original GCD pairs once. |

To rebuild the two longer programs from the repository root with the README's FlipJump 1.5.0 toolchain:

```bash
out=$(mktemp -d)
for program in fibonacci stability; do
    fj --asm -w 16 "fpga/$program.fj" -o "$out/$program.fjm" &&
        python tools/fjm_to_bin.py "$out/$program.fjm" "$out/$program.bin" &&
        cmp "fpga/$program.bin" "$out/$program.bin" || exit 1
done
```

After the selected suite passes, verify both restoration comparisons and the original LED patterns. If USB was disconnected mid-run, identify the boards again and restore from the printed backup directory with the current guest selectors. Exit the guest after restoration.

### Return the USB registrations

From the original host shell, stop this project's VM and return each device to the previous owner. Check both USB lists. The next FlipJump session can reuse the same disk, tools and checkout by repeating the handoff.

```bash
susi stop --project "$project" &&
    move_stick "$project" "$owner" "${sticks[0]}" &&
    move_stick "$project" "$owner" "${sticks[1]}"
susi usb list --project "$owner" --json
susi usb list --project "$project" --json
susi status --project "$project"
```

## What is connected

Every data contact connects to the **same numbered contact** on the other board through its own **330 Ω series resistor**. For example, A J2.9 connects to B J2.9. To use it for UART, assign TX at one end and RX at the other. Eight lanes also have a **4.7 kΩ resistor** to a local FPGA pin that controls the bias. Here is the complete circuit for the I²C data lane, including which side owns the resistor.

```text
A J1.3 (lane 8) ─── 330 Ω ───┬─── B J1.3 (lane 8)
                             │
                           4.7 kΩ
                             │
                             └─── B J3.7 (bias control)
```

| Connection | Contacts on each board | Wiring |
|---|---|---|
| Data | J2.1–4, J2.7–10, J1.3–10, J3.3–6 | One 330 Ω resistor per A–B pair |
| Ground | J1.2, J2.5, J2.11, J3.2 | Wire all four straight through to their matching contacts |
| 3.3 V supply | J1.1, J2.6, J2.12, J3.1 | Leave all four open on both ends. Each board uses its own USB supply. |
| Bias controls | J3.7–10 | Each connects through 4.7 kΩ to a data contact on the **same board**, as listed below |

On the assembled perfboard A is on the left and B on the right. To identify header contacts on either iCEstick, view the component side with USB pointing left. J1 is the upper row and J3 the lower row. Their far-right square pads are pin 1. The J2 socket marks pin 1 with a triangle at the lower right. The solder-side view is mirrored. Follow the socket contact numbers through the single-row J2 adapter. If building a second harness, use 2.54 mm headers for J1 and J3, short signal wires and a ground return alongside each bundle. [Original assembly drawings](https://github.com/bovi/open-pio/tree/main/fpga/harness/wiring)

## Pin constraints for a new project

Copy this PCF into an HX1K TQ144 project for either board. The example top-level ports are `inout [19:0] lane` and `inout [3:0] bias`. Rename the ports to match your RTL. The clock and host UART pins belong to each iCEstick and are separate from the 20 harness lanes.

```pcf
# 12 MHz oscillator
set_io clk 21

# Host UART: RX and TX from the FPGA perspective
set_io uart_rx_pin 9
set_io uart_tx_pin 8

# J2.1, J2.2, J2.3, J2.4
set_io lane[0]  78
set_io lane[1]  79
set_io lane[2]  80
set_io lane[3]  81

# J2.7, J2.8, J2.9, J2.10
set_io lane[4]  87
set_io lane[5]  88
set_io lane[6]  90
set_io lane[7]  91

# J1.3, J1.4, J1.5, J1.6
set_io lane[8]  112
set_io lane[9]  113
set_io lane[10] 114
set_io lane[11] 115

# J1.7, J1.8, J1.9, J1.10
set_io lane[12] 116
set_io lane[13] 117
set_io lane[14] 118
set_io lane[15] 119

# J3.3, J3.4, J3.5, J3.6
set_io lane[16] 62
set_io lane[17] 61
set_io lane[18] 60
set_io lane[19] 56

# Local bias controls: J3.7, J3.8, J3.9, J3.10
set_io bias[0] 48
set_io bias[1] 47
set_io bias[2] 45
set_io bias[3] 44
```

| Bias control | Data contact reached on A | Data contact reached on B |
|---|---|---|
| `bias[0]`, J3.7 | Lane 4, J2.7 | Lane 8, J1.3 |
| `bias[1]`, J3.8 | Lane 5, J2.8 | Lane 9, J1.4 |
| `bias[2]`, J3.9 | Lane 6, J2.9 | Lane 10, J1.5 |
| `bias[3]`, J3.10 | Lane 7, J2.10 | Lane 11, J1.6 |

Drive a bias control high for a pull-up, low for a pull-down, or leave it high-impedance to disable the bias. Start both designs with data and bias output enables cleared. For push-pull signals, give each lane one driver at a time and release it before changing owners. For open-drain signals, every participant drives low or releases the line. Disable internal pull-ups on externally biased data pins. For I²C, B drives its two bias controls high even when A is the controller. Both ends release SDA and SCL for idle high.

## A first exchange

These assignments have run together on the physical bench. They also work individually. Each row gives the signal directions needed in a replacement design.

| Interface | A | B |
|---|---|---|
| UART, 115200 baud, 8N1 | TX on lane 6 (J2.9), RX on lane 7 (J2.10) | RX on 6, TX on 7. A leaves the bias for both lanes disabled. |
| I²C, nominal 100 kHz | Controller on lane 8 (J1.3 SDA) and 9 (J1.4 SCL). Sample SCL after release to allow clock stretching. | Open-drain target at 7-bit address `0x50`. B enables the pull-ups with J3.7 and J3.8. |
| SPI, 1 MHz, mode 0, MSB first | Drive SCLK on lane 0, MOSI on 1 and active-low CS on 3. Read MISO on 2 (J2.1–4 in lane order). | Receive SCLK, MOSI and CS. Drive MISO when selected. |

For a first test with your own RTL, put a byte echo on B's harness UART. Send `0x55` from A on lane 6 and check that A receives `0x55` back on lane 7. This exercises a wire in each direction and both boards' clocks. Use the FTDI UARTs to command or observe the test if your images implement a host interface. [Reference peer implementations and measured exchanges](https://github.com/bovi/open-pio/tree/main/fpga/peers)

## Connect, identify and program

1. With the harness detached, measure about 330 Ω across each matching data pair, about 4.7 kΩ from each control to its local tap, and near 0 Ω across each ground pair. Check that unrelated lanes and the two supply rails are isolated.
2. Unplug both USB cables before fitting the harness. Power both boards before enabling any driver. If either existing image has unknown output enables, identify, back up and program each board with the harness detached first.
3. Identify the boards in the Linux environment that will run `iceprog`. Run `lsusb -d 0403:6010`, `lsusb -t` and `ls -l /dev/serial/by-path/`. Both bridges have the same USB ID. Map one board at a time if necessary. FTDI interface A programs that board's flash. Interface B is its host UART (path ending in `:1.1-port0`). With the original identification images installed, all five LEDs blink at 4 Hz on board A and 1 Hz on board B.
4. Set shell variables `device_a` and `device_b` to the corresponding `iceprog` selectors in the form `d:BBB/DDD`, using the current three-digit USB bus and device numbers. Record the UART paths separately as `uart_a` and `uart_b`. Recheck the device numbers after reconnecting USB.

The original bench images occupy the first 64 KiB flash sector. For replacement images that also fit in that sector and are written at offset zero, save and verify both originals before programming. For a larger image or a different offset, back up every sector the write will erase.

```sh
backup_dir=$(mktemp -d "$HOME/icestick-backup.XXXXXX")
iceprog -d "$device_a" -R 65536 "$backup_dir/A.bin" &&
  iceprog -d "$device_a" -c "$backup_dir/A.bin" &&
  iceprog -d "$device_b" -R 65536 "$backup_dir/B.bin" &&
  iceprog -d "$device_b" -c "$backup_dir/B.bin"
```

After both comparisons pass, program the target with `iceprog -d "$device_a" target.bin` and the peer with `iceprog -d "$device_b" peer.bin`. Check for `VERIFY OK` and final `cdone: high` on each board. After testing, release the outputs and restore the two sector backups with the same selectors.

```sh
iceprog -d "$device_a" "$backup_dir/A.bin" &&
  iceprog -d "$device_b" "$backup_dir/B.bin"
```

## Qualify the wiring and timing

For a pin-by-pin check, the Open PIO checkout supplies two diagnostic images and a UART scanner. From its root, run `make -C fpga/harness check` to build and simulate the fixtures. The physical test starts when you flash the indicated image from `fpga/harness/_build/` onto **both** boards and run the matching command. Restore the backups after both tests.

| Image on both boards | Command from the Open PIO root | Expected result |
|---|---|---|
| `harness-controls.bin` | `python3 fpga/harness/scan.py --sources controls "$uart_a" "$uart_b"` | All eight control-to-lane mappings match. The scanner identifies A by its tap pattern. |
| `harness-data.bin` | `python3 fpga/harness/scan.py --sources data "$uart_a" "$uart_b"` | All 20 lanes pass in both directions. Each driven lane returns to idle high after release. |

The assembled harness passed 6,144 drive-and-release cycles with zero mismatches on December 1, 2026. In a separate hardware test, a forwarded strobe passed at 25 MHz in both directions with push-pull drive, J2.1 as strobe, 19 data lanes and a 150 MHz filtered receiver. With all eight 4.7 kΩ pull-ups enabled, an open-drain fixture passed at 2.90625 MHz using J2.7 as strobe and seven data lanes. These rates apply to those drivers, loads and sampling circuits. Qualify a new project's timing in both directions with its intended image and wiring. [Diagnostic sources](https://github.com/bovi/open-pio/tree/main/fpga/harness) · [Measured rates and test conditions](https://github.com/bovi/open-pio/tree/main/fpga/harness_speed)
