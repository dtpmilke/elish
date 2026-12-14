from trace import *
def calls(targets):
    for s in p.sections:
        if not s.Characteristics&0x20000000:continue
        for a in range(s.VirtualAddress,s.VirtualAddress+s.Misc_VirtualSize-3,4):
            w=struct.unpack_from("<I",b,a)[0]
            if w>>26 in (5,37):
                t=a+(((w&0x3ffffff)^0x2000000)-0x2000000)*4
                if t in targets:yield a,t
if __name__=="__main__":
    for a,t in calls({int(x,16) for x in sys.argv[1:]}):print(hex(a),hex(t))
