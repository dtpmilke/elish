"""Typed resource audit from already captured HANG6 bytes; no transport."""
from pathlib import Path
import json,struct,hashlib,sys,importlib.util
root=Path(__file__).resolve().parents[4];out=Path(__file__).resolve().parent;walk=root/'work/runs/hang6-20261118-walk'
man=json.loads((walk/'manifest.json').read_text());analysis=json.loads((out/'hang6-analysis.json').read_text());pages={p['pa']:(walk/f"page-{p['pa']:x}.bin").read_bytes() for p in man['pages']};ttbr=man['derived']['root']
def lookup(va):
    table=ttbr;trace=[]
    for lev,shift in [(1,30),(2,21),(3,12)]:
        b=pages.get(table)
        if b is None:return {'status':'table_not_captured','missing_table':table,'trace':trace}
        ix=(va>>shift)&511;e=struct.unpack_from('<Q',b,ix*8)[0];trace.append({'level':lev,'table':table,'index':ix,'entry':e})
        if not e&1:return {'status':'invalid','trace':trace}
        base=e&0x0000fffffffff000
        if lev<3 and e&2:table=base;continue
        if lev==3 and not e&2:return {'status':'reserved','trace':trace}
        pa=base+(va&((1<<shift)-1));return {'status':'captured' if pa&~4095 in pages else 'leaf_valid_data_not_captured','pa':pa,'trace':trace}
def captured(va,n):
    l=lookup(va)
    if l['status']!='captured' or l['pa']%4096+n>4096:raise ValueError('typed data not captured')
    return pages[l['pa']&~4095][l['pa']%4096:l['pa']%4096+n]
report={'root':ttbr,'typed_resources':[],'embedded_descriptors':[]}
for label in ['child-01','child-02']:
    for r in analysis[label+'_typed_references']:
        va=r.get('address')
        if not va:continue
        rec={'source':label,**r,'table_evidence':lookup(va)};report['typed_resources'].append(rec)
        print('REF',label,hex(r['parent_word']),r.get('name',r['kind']),hex(va),json.dumps(rec['table_evidence']))
sampler=struct.unpack('<4I',captured(0x2900200460,16));tex=struct.unpack('<16I',captured(0x29002005c0,64))
spec=importlib.util.spec_from_file_location('ibdec',root/'work/tasks/nokd-20261115/ibdec/ibdec.py');ib=importlib.util.module_from_spec(spec);spec.loader.exec_module(ib);refs=ib.Refs()
for kind,va,values in [('A6XX_TEX_SAMP',0x2900200460,sampler),('A6XX_TEX_CONST',0x29002005c0,tex)]:
    row={'domain':kind,'va':va,'words':list(values),'fields':[{'word':i,'value':v,'text':refs.fmt_value(refs.desc[kind].get(i),v)} for i,v in enumerate(values)]};report['embedded_descriptors'].append(row)
    print('EMBEDDED',kind,hex(va))
    for r in row['fields']:print(r['word'],hex(r['value']),r['text'])
texbase=(tex[4]&~31)|((tex[5]&0x1ffff)<<32);flag=(tex[7]&~31)|((tex[8]&0x1ffff)<<32)
report['texture_surface']={'base':texbase,'flag':flag,'flag_enabled':bool(tex[3]&(1<<28)),'base_evidence':lookup(texbase),'flag_evidence':lookup(flag) if flag and tex[3]&(1<<28) else {'status':'not_applicable_disabled_zero'}}
print('TEXTURE_SURFACE',json.dumps(report['texture_surface']))
# Typed A6XX_UBO descriptor, not an arbitrary payload scan.
for p in analysis['child-02_packets']:
    if p['kind']=='type7' and p['opcode_or_register']==0x32 and p['word']==0xd3:
        pl=p['payload'];d=pl[3:]
        for i in range(0,len(d),2):
            lo,hi=d[i:i+2]
            if not lo and not hi:continue
            va=lo|((hi&0x1ffff)<<32);row={'slot':(pl[0]&0x3fff)+i//2,'va':va,'bytes':(hi>>17)*16,'descriptor_words':[lo,hi],'table_evidence':lookup(va)};report.setdefault('inline_UBOs',[]).append(row);print('UBO',json.dumps(row))
for name,va in [('timestamp_page',0x2900000008),('CP_START_BIN_prefix',0x2900110000),('async_VS_FS_page',0x2900150000),('vpre_VS',0x2901480000)]:print('NEXT',name,hex(va),json.dumps(lookup(va)))
(out/'hang6-resources.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
