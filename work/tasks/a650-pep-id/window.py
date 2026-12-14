"""Display focused static call-site context, including referenced labels."""
import sys,re
from inspect_pep import load,cs,pages

def labels(buf,target):
    s=buf[target:target+160]
    m=re.match(rb"(?:[ -~]\x00){4,}",s)
    if m: return m[0].decode("utf-16le")
    m=re.match(rb"[ -~]{4,}",s)
    return m[0].decode() if m else ""

def window(name,start,end,brief=False):
    pe,buf,_=load(name)
    previous=None
    for pc,_,op,args in cs.disasm_lite(buf[start:end],start):
        extra=""
        p=pages(buf,pc)
        if op=="add" and previous:
            fields=args.split(", ")
            if len(fields)==3 and fields[1]=="x"+str(previous[1]) and fields[2].startswith("#"):
                t=previous[0]+int(fields[2][1:],0)
                extra=f"  ; {t:x} "+labels(buf,t)
        previous=p
        if not brief or extra or op=="blr":
            print(f"{pc:x} {op} {args}{extra}")

if __name__=="__main__":
    window(sys.argv[1],int(sys.argv[2],16),int(sys.argv[3],16),len(sys.argv)>4)
