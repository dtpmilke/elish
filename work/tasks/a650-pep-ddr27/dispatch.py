from audit import *
base=p.OPTIONAL_HEADER.ImageBase
for a in range(0x16dd40,0x16de40,8):
    v=struct.unpack_from("<Q",b,a)[0]
    print(hex(a),hex(v-base if v>=base else v))
for pc,y,t in refs(p,b,range(0x16dd00,0x16de10,8)):print("ref",hex(pc),hex(t))
