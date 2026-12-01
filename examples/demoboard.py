"""Run a FlipJump RAM image on the selected design using TT MicroPython."""


class SpiRam:
    """Byte-mode SPI slave. Call after each manually generated CPU clock."""

    def __init__(self, image):
        self.memory = bytearray(8192)
        self.memory[:len(image)] = image
        self.bits = 0
        self.frame = 0
        self.sck = 0
        self.miso = 0

    def step(self, pins):
        sck = (pins >> 2) & 1
        if pins & 8:
            if self.bits:
                if self.bits != 32:
                    raise ValueError("incomplete SPI frame")
                command = self.frame >> 24
                address = (self.frame >> 8) & 65535
                if command == 2:
                    self.memory[address] = self.frame & 255
                elif command != 3:
                    raise ValueError("unknown SPI command")
            self.bits = self.frame = self.miso = 0
        elif sck and not self.sck:
            self.frame = (self.frame << 1) | ((pins >> 1) & 1)
            self.bits += 1
            if self.bits == 24:
                self.reply = self.memory[self.frame & 65535]
        elif self.sck and not sck and 24 <= self.bits < 32:
            self.miso = (self.reply >> (31 - self.bits)) & 1
        self.sck = sck
        return self.miso


def load_external(tt, image):
    def wait_ready(level):
        for _ in range(100):
            tt.clock_project_once()
            if bool(int(tt.uo_out.value) & 16) == level:
                return
        raise RuntimeError("loader handshake timed out")

    wait_ready(True)
    for byte in image:
        tt.ui_in.value = byte
        tt.uio_in.value = 0x30
        wait_ready(False)
        tt.uio_in.value = 0x10
        wait_ready(True)
    tt.uio_in.value = 0


def run(tt, path="half_adder.bin", inputs=(1, 1), emulate=True, limit=200000):
    """Return output bits in order. Set emulate=False for physical SPI RAM."""
    with open(path, "rb") as f:
        image = f.read(8193)
    if not 4 <= len(image) <= 8192:
        raise ValueError("expected a flat 4..8192 byte image")
    ram = SpiRam(image) if emulate else None
    tt.clock_project_stop()
    tt.reset_project(True)
    try:
        # Drive LOAD and VALID, plus MISO only in software-emulation mode.
        tt.uio_in.value = 0 if emulate else 0x10
        tt.uio_oe_pico.value = 0x31 if emulate else 0x30
        for _ in range(5):
            tt.clock_project_once()
        tt.reset_project(False)
        if not emulate:
            load_external(tt, image)
        index = 0
        tt.ui_in.value = inputs[0] if inputs else 0
        output = []
        for _ in range(limit):
            tt.clock_project_once()
            if emulate:
                tt.uio_in.value = ram.step(int(tt.uio_out.value))
            status = int(tt.uo_out.value)
            if status & 8:
                index += 1
                tt.ui_in.value = inputs[index] if index < len(inputs) else 0
            if status & 2:
                output.append(status & 1)
            if status & 4:
                return output
        raise RuntimeError("CPU clock limit exceeded")
    finally:
        tt.reset_project(True)
        tt.clock_project_once()
        tt.uio_oe_pico.value = 0
