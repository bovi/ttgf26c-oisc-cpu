"""Independent reference for the eight diagnostic bytes emitted by stability.fj."""


def stability_checkpoints():
    state = 0xACE1
    checkpoints = bytearray()
    for _ in range(8):
        for _ in range(256):
            feedback = 0xB400 if state & 1 else 0
            state = (state >> 1) ^ feedback
        checkpoints.append((state ^ (state >> 8)) & 0xFF)
    return bytes(checkpoints)
