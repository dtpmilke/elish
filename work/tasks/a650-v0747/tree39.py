from refs39 import *
def q(a): return struct.unpack_from('<Q',b,a)[0]
def ptr(a):return q(a)-base
def word(a):return struct.unpack_from('<I',b,a)[0]
def tree(root):
    stack=[root]
    seen=set()
    while stack:
        a=stack.pop()
        if a==-base:continue
        assert 0<a<len(b)-32 and a not in seen
        seen.add(a)
        yield q(a),ptr(a+8)
        stack.extend([ptr(a+16),ptr(a+24)])
if __name__=='__main__':
    for root in [0x1b6848,0x1a88a0]:
        t=list(tree(root))
        print(hex(root),len(t),[(k>>32,k&0xffffffff,hex(v)) for k,v in t if k>>32==21 or not k&0xffffffff][:30])
    for x in [0x183a10,0x185f44]:
        print([(hex(i),word(i-4),b[i:i+32].split(bytes(1))[0]) for i in range(x-2*0x44,x+3*0x44,0x44)])
