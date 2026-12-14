"""Build an elish-only A003 candidate in memory. No GMU, MMIO or driver access."""
from pathlib import Path
from dataclasses import dataclass
import hashlib, re, struct
ROOT=Path(r'C:\elish-pc\work')
RUN=ROOT/'runs/fwt4b-post-20261118-hfi-qdata.bin'
LOG=ROOT/'tasks/gpu0-trial-20261213/kd-icb/console.log'
def pin(data,digest):
    if hashlib.sha256(data).hexdigest()!=digest: raise ValueError('evidence hash')
    return data
def read_db():
    tag=LOG.read_text(errors='replace').split('\nICBCAP_CMD_DB\n')[1].split('\nICBCAP_DONE')[0]
    page=b''.join(
        bytes.fromhex(a+' '+b) for a,b in re.findall(
        r'^[0-9a-f]+\x60[0-9a-f]+\s+([0-9a-f ]{23})-([0-9a-f ]{23})',tag,re.M|re.I))
    pin(page,'e3ae3438165c528ea2b0e68b54af73feeeaad5884e1a0171d5f74975cba4daef')
    if len(page)!=4096 or page[:8]!=bytes.fromhex('01000000db30030c'):raise ValueError('CMD DB')
    sections=[struct.unpack_from('<5H',page,8+16*i) for i in range(8)]
    (_,h,aux,n,_),=[s for s in sections if s[0]==5]
    out={}
    for i in range(n):
        nm,_,_,addr,size,off=struct.unpack_from('<8sIIIHH',page,0x90+h+24*i)
        name=nm.rstrip(b'\0').decode()
        if name in out or size!=8 or 0x90+aux+off+size>len(page):raise ValueError('BCM')
        out[name]=(addr,*struct.unpack_from('<IHBB',page,0x90+aux+off))
    return out
def read_archive():
    raw=pin(RUN.read_bytes(),'d24a45f3e86f78b2635ff6ab99c151c373fbc2143088b0d3e0daa23a0802e6e6')
    a,b=(struct.unpack_from('<160I',raw,offset) for offset in (0x780,0xb80))
    for msg in (a,b):
        resp=struct.pack('<III',0x10303,msg[0],0)
        if raw[4096:8192].count(resp)!=1:raise ValueError('missing distinct GMU ACK')
    if a[1:]!=b[1:]:raise ValueError('archive inconsistent')
    return a
@dataclass(frozen=True)
class CnocPolicy:
    wait_mask: int
    # This value needs a transport-specific confirmation before live use.
def candidate(ref, db, sequence, policy):
    if not isinstance(policy,CnocPolicy) or not 0<=policy.wait_mask<=3:
        raise ValueError('explicit two-command wait policy required')
    if not 0<=sequence<=0xfff or len(ref)!=160 or ref[0]&0xfffff!=0xa003:
        raise ValueError('A003 envelope')
    if ref[1:6]!=(11,4,3,1,1):raise ValueError('out-of-profile archive')
    exact={'SN11':(0x500a4,530000,16,3,0),'CN0':(0x50074,20000,4,5,0),
           'MC0':(0x50000,2700000,16,0,0),'SH0':(0x50004,4000000,64,1,0),
           'ACV':(0x5007c,1,0,11,0)}
    if any(db.get(name)!=rec for name,rec in exact.items()):
        raise ValueError('unknown board IDs or RPMh auxiliary data')
    if ref[6:10]!=(0x500cc,0x500a4,0x50074,0x50064) or ref[24:27]!=(0x50000,0x50004,0x5007c):
        raise ValueError('unexpected archived routes')
    if any(ref[10:12]) or any(ref[27:32]):
        raise ValueError('nonzero address padding')
    if tuple(ref[12+6*r+1:12+6*r+3] for r in range(2))!=(
          (0x40000000,0x40000000),(0x60000001,0x60000001)):
        raise ValueError('unexpected CNOC values')
    for row in range(16):
        if any(ref[32+8*row+(3 if row<11 else 0):40+8*row]):
            raise ValueError('unexpected DDR padding')
    out=list(ref)
    out[0]=(sequence<<20)|0xa003
    out[2]=2
    out[4]=policy.wait_mask
    out[6:12]=[exact['SN11'][0],exact['CN0'][0],0,0,0,0]
    for row in range(2):
        base=12+6*row
        out[base:base+6]=[ref[base+1],ref[base+2],0,0,0,0]
    return tuple(out)
def main():
    ref=read_archive()
    db=read_db()
    for mask in range(4):
        msg=candidate(ref, db, 0xfff, CnocPolicy(mask))
        assert msg[0]==0xfff0a003 and msg[2]==2 and msg[4]==mask
        assert msg[6:12]==(0x500a4,0x50074,0,0,0,0)
        assert msg[24:]==ref[24:]
        assert not {0x50088,0x5008c,0x500cc,0x50064}.intersection(msg[6:12])
    unknown=tuple(ref[:6])+(0x50088,)+ref[7:]
    faults=[(ref,db,0,None),(ref,db,0,CnocPolicy(4)),(ref,db,0x1000,CnocPolicy(1)),
            (ref,{**db,'SN11':db['SH0']},0,CnocPolicy(1)),(unknown,db,0,CnocPolicy(1)),
            (ref[:-1],db,0,CnocPolicy(1))]
    for f in faults:
        try:candidate(*f)
        except ValueError:pass
        else:raise AssertionError('rejected condition required')
    print('2 separate archived A003 ACKs, live AUX metadata pinned.')
    print('PASS: native-route candidate preserves DDR rows; drops 2 unmatched CNOC votes; 6 controls.')
    print('No live wait policy or GMU submission implemented/verified.')
if __name__=='__main__':main()

