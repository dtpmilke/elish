"""Saved startup-failure ring/log only. No target access or sealed-file writes."""
from pathlib import Path
import struct,json,re,hashlib,collections
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[3];RUN=ROOT/'work/runs';TAG='hang8-20261118'
sha=lambda b:hashlib.sha256(b).hexdigest()
def decode(path,base):
    b=path.read_bytes();rows=[]
    assert len(b)==0x2800
    for off in range(0,len(b),40):
        ts,seq,lr,*args=struct.unpack_from('<Q8I',b,off)
        if ts or seq or lr:rows.append({'slot':off//40,'sequence':seq,'timestamp':ts,'logger_return_low32':lr,'return_rva':(lr-base)&0xffffffff,'error_id':args[-1],'args':args[:-1]})
    return sorted(rows,key=lambda x:x['sequence'])
def main():
    logpath=RUN/f'{TAG}-start-failed-kd.log';log=logpath.read_text(errors='replace');markers=list(re.finditer(r'>>> \.echo __KD_INITIAL_STOP_[^\r\n]+',log));start=markers[-1].start() if markers else 0;current=log[start:]
    unloads=list(re.finditer(r'Unload module qcdxkm8250.sys at ([0-9a-fA-F`]+)',current));assert unloads
    base=int(unloads[-1][1].replace('`',''),16)&0xffffffff;rows=decode(RUN/f'{TAG}-start-failed-l0.bin',base)
    # H7 source base is independently constrained by its shared logger call RVA,
    # only for ASLR normalization of the retained startup prefix comparison.
    h7path=RUN/'hang7-20261118-ring-flt-l0.bin';h7raw=decode(h7path,0);first=next(x for x in h7raw if x['error_id']==0x1ae3);h7base=(first['logger_return_low32']-0x297808)&0xffffffff;h7=decode(h7path,h7base)
    common=[]
    for one,two in zip(rows,h7):
        if (one['error_id'],one['args'],one['return_rva'])!=(two['error_id'],two['args'],two['return_rva']):break
        common.append(one['sequence'])
    actualSA=list(re.finditer(r'(?m)^\[SA-DDI-RET\]\r?\nw0=([0-9a-fA-F]+)',current))
    r={'input_sha256':{'log':sha(logpath.read_bytes()),'L0':sha((RUN/f'{TAG}-start-failed-l0.bin').read_bytes())},'log_current_start_character':start,'module_low32_base':base,'record_count':len(rows),'IDs':dict(collections.Counter(x['error_id'] for x in rows)),'records':rows,'H7_common_initial_sequences':common,'H7_first_divergence':h7[len(common)],'H8_first_divergence':rows[len(common)],'actual_StartAdapter_returns':[int(x[1],16) for x in actualSA],'qcdx_unload_count_current_segment':len(unloads),'bounded_order':'46of256 occupied slots0..45, increasing saved sequence/timestamps; not a recovered runtime cursor'}
    import pefile
    from capstone import Cs,CS_ARCH_ARM64,CS_MODE_ARM
    f=ROOT/'work/dev/p1x/qcdxkm8250-s4a-p1x.unsigned.sys';data=f.read_bytes();assert sha(data)=='9a261773186e662603fb1478be184de0dee5418571c00edf02a55b2f9a6020ce';pe=pefile.PE(data=data);cs=Cs(CS_ARCH_ARM64,CS_MODE_ARM)
    r['p1x_windows']={}
    for lo,hi,name in [(0x2b4e00,0x2b4e38,'E91_false_initialize'),(0x2b54c4,0x2b54f4,'E91_cleanup_bool_return'),(0x29c5e4,0x29c678,'dispatcher_callback_loop'),(0x29c6b8,0x29c6dc,'3299_callback_slot_index'),(0x29c768,0x29c774,'dispatcher_failure_flag_store'),(0x2941b0,0x2941f4,'86d_failed_NTSTATUS'),(0x2947ac,0x294834,'998_cleanup_error')]:
        off=pe.get_offset_from_rva(lo);r['p1x_windows'][name]=[{'rva':i.address,'instruction':i.mnemonic+' '+i.op_str} for i in cs.disasm(data[off:off+hi-lo],lo)]
    (OUT/'hang8-start-failed-analysis.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2));return 0
if __name__=='__main__':raise SystemExit(main())
