"""Read saved queue indices/pending messages; no chronological ring inference."""
import argparse
import json
import struct
from pathlib import Path

def decode(directory, prefix):
    read=lambda name: (directory/(prefix+'-'+name+'.bin')).read_bytes()
    h, headers, queues=read('H'),read('hfi-q118'),read('hfi-qdata')
    assert len(h)==0x1c00 and len(headers)==0x90 and len(queues)==0x3000
    u=lambda b,o: struct.unpack_from('<I',b,o)[0]
    result={'prefix':prefix,'timeout_counter_at_capture':u(h,0x196c),'start_counter':u(h,0x1970),'queues':[]}
    for q in range(3):
        words=struct.unpack_from('<12I',headers,q*0x30)
        r,w=words[10:12]
        assert r<0x400 and w<0x400
        pending=(w-r)%0x400
        row={'queue':q,'read':hex(r),'write':hex(w),'pending_dw':pending}
        if q==0:
            messages=[]
            cursor=r
            left=pending
            while left:
                header=u(queues,cursor*4)
                size=(header>>8)&0xff
                if size==0 or size>left:
                    row['parse_warning']='Invalid/truncated message size; no further inference'
                    break
                payload=[u(queues,((cursor+i)%0x400)*4) for i in range(size)]
                messages.append({'index':hex(cursor),'seq':hex(header>>20),'id':hex(header&0xff),'words':[hex(x) for x in payload]})
                cursor=(cursor+size)%0x400
                left-=size
            row['pending_messages']=messages
        result['queues'].append(row)
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('prefix')
    p.add_argument('--directory',type=Path,default=Path(__file__).resolve().parents[2]/'runs')
    a=p.parse_args()
    print(json.dumps(decode(a.directory,a.prefix),indent=2))
