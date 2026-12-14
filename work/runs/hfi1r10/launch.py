"""Read-only r10 observations around command DMA, expressed as KD printf fragments.

The coordinator supplies a fresh image base, boot identity and thread/CPU/SP for
each line. No address or OS object recovered from the old boot is reused.
"""
GATE_RVA = 0xF40FC
HANDLE_TABLE_RVA = 0x21E380

# Both adjacent trigger stores execute uninterrupted between these observations.
# dsi0/dsi1 identify controller bases. The trigger is at +0x90, INT_CTRL at +0x110.
PAIR_FIELDS = 'job=%p port=%x index=%x mask=%x h0=%p h1=%p dsi0=%p dsi1=%p value=%x'
PAIR_ARGS = '@x21,@w23,@w26,dwo(@sp+0x20),poi(@x21+0x18),poi(@x21+0x20),@x8,@x9,@w10'
ARM_FIELDS = 'port=%x handle=%p classes=%x addr=%p'
ARM_ARGS = '@w20,@x25,@w13,(@x10+0x110)'

SPECS = [
    ('PAIR_BEGIN', 0xF4110, PAIR_FIELDS, PAIR_ARGS),
    ('PAIR_DONE', 0xF4118, PAIR_FIELDS, PAIR_ARGS),
    ('ARM_READ', 0x100C14, ARM_FIELDS + ' raw=%x', ARM_ARGS + ',@w11'),
    # On this image the branch at 100c5c is reached by fallthrough after the store.
    # The registers still contain the exact address and word submitted by the CPU.
    ('ARM_DONE', 0x100C5C, ARM_FIELDS + ' written=%x', ARM_ARGS + ',@w11'),
    ('WAIT_OBJECT', 0x1058F4, 'handle=%p class=%x obj=%p ms=%x', '@x21,@w20,@x0,@w1'),
    ('WAIT_RETURN', 0xF4154, 'job=%p handle=%p result=%x left=%x',
     '@x21,@x20,@w0,dwo(@sp+0x18)'),
    # W10 is a native register sample only in the partial-disable path (classes != 1f).
    ('DISARM_READ', 0x1272E0, 'port=%x classes=%x raw=%x', '@w0,@w1,@w10'),
]
specs = SPECS

# Optional debugger read in the SAME stop as ARM_DONE. The caller must write
# ARM_DONE independently, then wrap this sample in its own .catch. Missing,
# inaccessible and cached samples must never be reported as native readback.
ARM_AFTER_FIELDS = ARM_FIELDS + ' raw=%x'
ARM_AFTER_ARGS = ARM_ARGS + ',dwo(@x10+0x110)'
ARM_AFTER_GUARD = '(@w20 == 1) & (@w13 & 1) & $vvalid(@x10+0x110,4)'

# Full mapped-image identity plus bytes at the probe sites, both neighbors
# of the paired stores, and the instructions producing the observed registers.
EXPECTED_BYTES = {
    0xF40FC: '930600d069da47f92a00805228514291295942910a9100b92a9100b905000014',
    0xF4150: '44450094e3430091',
    0x100C0C: '2a5142914b1141b94d000036',
    0x100C50: '8901088b2a5142914b1101b9cbffff17',
    0x1058E4: '27000094000100b4c10240b9130080521951ff97',
    0x1272D0: 'a8d947f909010c8b2a5142914a1141b948791e12',
}


def verify(image):
    for rva, expected in EXPECTED_BYTES.items():
        code = bytes.fromhex(expected)
        if image.get_data(rva, len(code)) != code:
            raise ValueError(f'Unexpected command DMA instructions at RVA {rva:#x}')


def event_slot_addresses(image_base, handle, context):
    """Compute addresses for a *validated*, current-boot DSI1 class-1 handle.

    Read the table slot first, then use its observed pointer for context.
    Look up the returned object slot and cross-check its contents with WAIT_OBJECT.
    """
    if not 0 <= handle <= 0xffffffff or handle & 0xff != 1:
        raise ValueError('Handle does not select DSI1')
    index = (handle >> 8) & 0xff
    if index >= 11:
        raise ValueError('DSI1 handle context index outside 11-entry table')
    if any(v >> 48 != 0xffff or v % 8 for v in (image_base, context)):
        raise ValueError('A current kernel image base and aligned context pointer are required')
    return image_base + HANDLE_TABLE_RVA + 8 * index, context + 0xB58

def arm_after(owner):
    """Log the optional debugger sample only after the completed-store record."""
    return (f'.catch {{ .if ({ARM_AFTER_GUARD}) {{ .printf "R10-ARM_AFTER '
            f'{ARM_AFTER_FIELDS} thread=%p cpu=%p sp=%p owner={owner}", '
            f'{ARM_AFTER_ARGS}, @$thread, @$prcb, @sp; .echo }} }}')


EXTRA = {'ARM_DONE': arm_after}
FILTERS = {'DISARM_READ': '@w1 != 0x1f'}
