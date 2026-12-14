import runpy, pathlib, struct
d=pathlib.Path(__file__).resolve().parent
m=runpy.run_path(str(d.parent/'a003-elish.py'))
ref=m['read_archive']()
db=m['read_db']()
work=d.parents[2]
data=(work/'a650-v0715/tests/icb-live.bin').read_bytes()
m['pin'](data,'e3ae3438165c528ea2b0e68b54af73feeeaad5884e1a0171d5f74975cba4daef')
(d/'icb-live.bin').write_bytes(data)
(d/'archived.bin').write_bytes(struct.pack('<160I',*ref))
for label,mask in [('archive',1),('oem',0)]:
    payload=m['candidate'](ref,db,0xfff,m['CnocPolicy'](mask))
    (d/f'expected-{label}.bin').write_bytes(struct.pack('<160I',*payload))

