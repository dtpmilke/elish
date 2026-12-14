"""P1X host evidence for R9. This module never attaches or sends a KD command."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT/'work/tasks/gmu-fwt1-20261117/hfi1r6'))
from logger import rows

PUBLISH_RVA = 0x2bebc8
BP_ID = 20
QSIZE = 0x400
SIGNED = ROOT/'work/dev/signed/qcdxkm8250-s4a-p1x.sys'
SIGNED_SHA = '00c52ca3325deba86d59d3c76eb35e342872a5ccae65a4576801c991c670e507'


def checked_image(image):
    ref = SIGNED.read_bytes()
    data = Path(image).read_bytes()
    if hashlib.sha256(ref).hexdigest() != SIGNED_SHA:
        raise ValueError('P1X reference hash mismatch')
    def window(pe, start, end):
        head = struct.unpack_from('<I',pe,60)[0]
        count=struct.unpack_from('<H',pe,head+6)[0]
        tbl=head+24+struct.unpack_from('<H',pe,head+20)[0]
        for n in range(count):
            off=tbl+40*n
            _,rva,raw,ptr=struct.unpack_from('<4I',pe,off+8)
            if rva <= start < end <= rva+raw:
                if ptr+end-rva > len(pe):
                    break
                return pe[ptr+start-rva:ptr+end-rva]
        raise ValueError('host instruction range missing')
    for start,end in ((0x2be938,0x2bebd8),(0x2b97a0,0x2b97c4)):
        if window(ref,start,end) != window(data,start,end):
            raise ValueError('publisher or AO counter code changed')


class HostPlan:
    def __init__(self, base, owner, image=SIGNED):
        if not re.fullmatch('[a-f0-9]{32}', owner):
            raise ValueError('invalid owner')
        if type(base) is not int or not 0xffff800000000000 <= base <= 2**64-0x35b000 or base % 4096:
            raise ValueError('invalid module base')
        checked_image(image)
        self.address = base + PUBLISH_RVA
        self.owner = owner

    @property
    def body(self):
        qh = 'poi(@x20+0x118)'
        ring = 'poi(poi(@x20+0x120)+0x18)'
        old = '(@w11-@w22-@w26)'
        header = f'dwo({ring}+({old}*4))'
        cap, rd, wr = (f'dwo({qh}+0x{x:x})' for x in (12,40,44))
        conditions = ('@w22 == 4', '@w26 == 0', '@w10 == 1',
                      '@x9 == (poi(@x21+0x18)+0x1e000)',
                      f'{cap} == 0x400', f'{old} < 0x400', f'({header} & 0xfffff) == 0x41e')
        # Emit the AO timestamp after descriptor loads, still before the
        # doorbell instruction. gc resumes immediately inside this breakpoint.
        fmt = f'[HFI-PUB:{self.owner}] pc=%I64x hdr=%08x rd=%x wr=%x cap=%x old=%x len=%x pad=%x ao=%08x'
        args = ', '.join(('@pc', header, rd, wr, cap, old, '@w22','@w26','dwo(@x9+0x220)'))
        expr = f'.printf "{fmt}", {args}; .echo'
        for condition in reversed(conditions):
            expr = f'.if ({condition}) {{ {expr} }}'
        return f'.catch {{ {expr} }}; gc'

    def install(self, listing):
        for ident, (_, row) in rows(listing).items():
            loc = row.split('"',1)[0].lower().replace('`','')
            if ident == BP_ID or f'{self.address:016x}' in loc or re.search(r'qcdxkm8250\+0x0*2bebc8\b',loc):
                raise ValueError('publication breakpoint slot or address occupied')
        return f'bp{BP_ID} 0x{self.address:x} "'+self.body.replace('"',r'\"')+'"'

    def clear(self, listing):
        entry = rows(listing).get(BP_ID)
        if entry is None:
            return None
        state,row=entry
        m=re.fullmatch(r'([\da-fA-F]{8}`?[\da-fA-F]{8})\s+0001\s+\(0001\)\s+(?:qcdxkm8250\+0x2bebc8\s+)?"(.+)"',row)
        if (not m or state!='e' or int(m[1].replace('`',''),16)!=self.address or
                m[2] not in (self.body,self.body.replace('"',r'\"'))):
            raise ValueError('foreign or unverified ID20')
        return 'bc 20'

    def decode(self, raw, epoch):
        if not epoch:
            raise ValueError('missing confirmed run epoch')
        marker = f'[HFI-PUB:{self.owner}]'
        pattern=re.compile(re.escape(marker) +
            r' pc=([0-9a-fA-F]{16}) hdr=([0-9a-fA-F]{8}) rd=([\da-fA-F]+) wr=([\da-fA-F]+)'
            r' cap=([\da-fA-F]+) old=([\da-fA-F]+) len=([\da-fA-F]+) pad=([\da-fA-F]+) ao=([0-9a-fA-F]{8})')
        result=[]
        for index,line in enumerate(raw.splitlines(),1):
            line=re.sub(r'^(?:\s*(?:\d+:\s*)?kd>\s*)+', '', line).strip()
            if not line.startswith(marker):
                continue
            m=pattern.fullmatch(line)
            if not m:
                raise ValueError(f'partial host publication at transcript line {index}')
            pc,hdr,rd,wr,cap,old,length,pad,ticks=(int(t,16) for t in m.groups())
            if (pc!=self.address or hdr & 0xfffff != 0x41e or cap!=QSIZE or length!=4 or pad
                    or max(rd,wr,old)>=cap or (old+length)%cap!=wr):
                raise ValueError(f'inconsistent host publication at transcript line {index}')
            result.append(dict(kind='host_publication', epoch=epoch, owner=self.owner, header=hdr,
                sequence=hdr>>20, rd=rd, wr=wr, size=cap, packet_index=old, length_dwords=length,
                clock_domain='gmu_ao32', ticks=ticks, position='after_wr_before_doorbell',
                doorbell_issued=None, source='kd_r9', line=index))
        return result


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('raw', type=Path)
    parser.add_argument('--base',type=lambda s:int(s,0),required=True)
    parser.add_argument('--owner',required=True)
    parser.add_argument('--epoch',required=True)
    parser.add_argument('--image',type=Path,default=SIGNED)
    args=parser.parse_args()
    print(json.dumps(HostPlan(args.base,args.owner,args.image).decode(args.raw.read_text(),args.epoch),indent=2))
