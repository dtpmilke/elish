import hivex
h=hivex.Hivex('SYSTEM')
root=h.root()
def child(n,name):
    try: return h.node_get_child(n,name)
    except Exception: return None
cs=child(root,'ControlSet001'); svc=child(cs,'Services')
def vals(n):
    out={}
    for v in h.node_values(n):
        k=h.value_key(v)
        t,l=h.value_type(v)
        try:
            if t==4: out[k]=h.value_dword(v)
            elif t in (1,2): out[k]=h.value_string(v)
            else: out[k]=h.value_value(v)[1][:16].hex()
        except Exception as e: out[k]='?'
    return out
res=[]
for c in h.node_children(svc):
    name=h.node_name(c)
    so=child(c,'StartOverride')
    if so:
        res.append((name, vals(c).get('Start'), vals(so)))
print(len(res),'with StartOverride')
for r in sorted(res): print(r)
# wifi / touch related
for key in ('ath','qcwlan','wlan','WlanSvc','elishnt','elishts','qci2c','qcgpio','qcgpio_i','qcspmi','qcpmic','qcscm','qcpep','nvtbb','elishtsens','nvt','hidi2c'):
    n=child(svc,key)
    if n: print(key,vals(n).get('Start'),vals(n).get('ImagePath'), 'SO' if child(n,'StartOverride') else '')
# last good control set
sel=child(root,'Select'); print('Select',vals(sel))
