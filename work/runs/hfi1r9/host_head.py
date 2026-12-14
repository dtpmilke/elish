"""Bracket the existing GMU ring dump using the verified STEP_AT_RETURN stop.

Send each generated read through an acknowledged, exclusive KD transport. The
coordinator must check the same boot/session/stop before and after each read
and keep the ring dump between the two reads. No debugger is opened here.
"""
import re
import struct


def kernel_va(value, alignment, span):
    return type(value) is int and 0xffff800000000000 <= value <= (1<<64)-span and value % alignment == 0


class HeadPlan:
    def __init__(self, anchor, h_bytes):
        if (anchor.get('origin') not in ('STEP_AT_RETURN', 'THREAD_BREAK_AT_RETURN') or not anchor.get('session')
                or not anchor.get('module_incarnation') or not anchor.get('break_since')
                or type(anchor.get('boot_id')) is not int
                or not re.fullmatch('[a-f0-9]{32}',anchor.get('owner',''))
                or not kernel_va(anchor.get('thread'),8,8)
                or not kernel_va(anchor.get('module_base'),4096,0x35b000)):
            raise ValueError('confirmed STEP_AT_RETURN identity required')
        if len(h_bytes)!=0x1c00 or struct.unpack_from('<I',h_bytes,0x78)[0]!=0xdeadbeef:
            raise ValueError('incomplete H snapshot or wrong H tag')
        self.mmio=struct.unpack_from('<Q',h_bytes,0x18)[0]
        self.ring=struct.unpack_from('<Q',h_bytes,0x1a48)[0]
        if not kernel_va(self.mmio,4096,0x1e654) or not kernel_va(self.ring,8,0x4000):
            raise ValueError('invalid MMIO bank or journal pointer')
        self.anchor = {k:anchor[k] for k in ('owner','session','boot_id','module_incarnation','break_since','thread','module_base')}
        self.pc = self.anchor['module_base'] + 0x2bec5c

    def marker(self, phase):
        if phase not in ('before','after'):
            raise ValueError('expected before or after')
        return f'[HFI-R9-HEAD:{self.anchor["owner"]}:{phase}]'

    def command(self, phase):
        mark=self.marker(phase)
        hi=f'dwo(0x{self.mmio+0x1e224:x})'
        lo=f'dwo(0x{self.mmio+0x1e220:x})'
        head=f'dwo(0x{self.mmio+0x1e404:x})'
        def timepart(label):
            return f'.printf "{mark} {label}=%08x,%08x,%08x", {hi}, {lo}, {hi}; .echo'
        # Separate debugger commands enforce sampling of the head between
        # clock samples, even when the firmware is running while CPUs stop.
        middle=(f'.printf "{mark} raw=%08x h=%I64x mmio=%I64x ring=%I64x thread=%I64x", '
                f'{head}, @x21, poi(@x21+0x18), poi(@x21+0x1a48), @$thread; .echo')
        expr='; '.join((timepart('start'), middle, timepart('end')))
        conditions=(f'@pc == 0x{self.pc:x}',f'@lr == 0x{self.pc:x}', '@w23 == 0x102',
                    f'@$thread == 0x{self.anchor["thread"]:x}', 'dwo(@x21+0x78) == 0xdeadbeef',
                    f'poi(@x21+0x18) == 0x{self.mmio:x}',f'poi(@x21+0x1a48) == 0x{self.ring:x}')
        for cond in reversed(conditions):
            expr=f'.if ({cond}) {{ {expr} }}'
        return expr

    def parse(self, raw, phase):
        mark=self.marker(phase)
        lines=[re.sub(r'^(?:\s*(?:\d+:\s*)?kd>\s*)+', '', line).strip() for line in raw.splitlines()]
        items=[line[len(mark)+1:] for line in lines if line.startswith(mark+' ')]
        if len(items)!=3:
            raise ValueError('missing or repeated head sample')
        def ao(text,key):
            m=re.fullmatch(key+r'=([0-9a-fA-F]{8}),([0-9a-fA-F]{8}),([0-9a-fA-F]{8})',text)
            if not m or int(m[1],16)!=int(m[3],16):
                raise ValueError('invalid or torn AO snapshot')
            return (int(m[1],16)<<32) | int(m[2],16)
        start,end=ao(items[0],'start'),ao(items[2],'end')
        m=re.fullmatch(r'raw=([0-9a-fA-F]{8}) h=([0-9a-fA-F]{16}) mmio=([0-9a-fA-F]{16}) '
                       r'ring=([0-9a-fA-F]{16}) thread=([0-9a-fA-F]{16})',items[1])
        if not m or end<start:
            raise ValueError('invalid producer head or AO order')
        rawreg,h,mmio,ring,thread=(int(v,16) for v in m.groups())
        slot=rawreg & 0xffff
        if (mmio!=self.mmio or ring!=self.ring or thread!=self.anchor['thread']
                or not kernel_va(h,8,0x1c00) or slot>=1024):
            raise ValueError('identity or producer index mismatch')
        return dict(phase=phase, anchor=dict(self.anchor), h=h, ring=ring, mmio=mmio,
                    raw_register=rawreg, next_slot=slot, ao64_start=start, ao64_end=end)

    def compare(self, before, after):
        if (before['phase']!='before' or after['phase']!='after' or
                before['anchor']!=self.anchor or after['anchor']!=self.anchor or
                before['h']!=after['h'] or before['ring']!=after['ring'] or
                before['mmio']!=after['mmio'] or before['ao64_end']>after['ao64_start']):
            raise ValueError('bracket crosses identity or time discontinuity')
        same = before['next_slot']==after['next_slot']
        return dict(compatible=True, same_sampled_head=same,
                    next_slot=before['next_slot'] if same else None,
                    ao64_samples=[before['ao64_start'],before['ao64_end'],
                                  after['ao64_start'],after['ao64_end']],
                    before=before, after=after)
