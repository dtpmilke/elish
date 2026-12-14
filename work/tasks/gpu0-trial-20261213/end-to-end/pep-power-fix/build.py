from pathlib import Path
import re, hashlib, subprocess
P=Path(__file__).resolve().parent
R=Path(r'C:\elish-pc')
src=R/'work/tasks/clean-install-20261206/gpu-ssh/live-SSD3.dsl'
aml=src.with_suffix('.aml')
assert hashlib.sha256(aml.read_bytes()).hexdigest()=='d06300e142a99124892a8a700102d9b77bb72c8c76de0109e5b7ac50874bda3e'
body=src.read_text(encoding='utf-8-sig')
rx=r'(?ms)(        Method \(_PS0, 0, Serialized\).*?)(?=        Method \(_PS3, 0, Serialized\))'
original,=re.findall(rx,body)
assert 'GMNC |= One' in original and 'GSDV |= One' in original and 'GAHB |= One' in original and 'PS0R = 0x02' in original
new=r'''        Method (_PS0, 0, Serialized)
        {
            PS0R = Zero
            Local0 = GMNC
            Local2 = GSDV
            If (((Local0 == 0xFFFFFFFF) || (Local2 == 0xFFFFFFFF)))
            {
                PS0R = 0x04
            }
            Else
            {
                GMNC = (Local0 | One)
                GSDV = (Local2 | One)
                Local0 = CXGD
                If (((Local0 != 0xFFFFFFFF) && ((Local0 & 0x80000000) == Zero)))
                {
                    CXGD = (Local0 & 0xFFFFFFFE)
                    Local1 = 0x64
                    Local0 = CXGD
                    While (((Local0 != 0xFFFFFFFF) && ((Local0 & 0x80000000) == Zero) && (Local1 > Zero)))
                    {
                        Stall (0x0A)
                        Local1--
                        Local0 = CXGD
                    }
                }
                If ((Local0 == 0xFFFFFFFF))
                {
                    PS0R = 0x04
                }
                ElseIf (((Local0 & 0x80000000) == Zero))
                {
                    PS0R = 0x02
                }
                Else
                {
                    Local2 = GAHB
                    If ((Local2 == 0xFFFFFFFF))
                    {
                        PS0R = 0x04
                    }
                    Else
                    {
                        GAHB = (Local2 | One)
                        Local1 = 0x64
                        Local2 = GAHB
                        While (((Local2 != 0xFFFFFFFF) && ((Local2 & 0x80000001) != One) && (Local1 > Zero)))
                        {
                            Stall (0x0A)
                            Local1--
                            Local2 = GAHB
                        }
                        Local0 = CXGD
                        If (((Local0 == 0xFFFFFFFF) || (Local2 == 0xFFFFFFFF)))
                        {
                            PS0R = 0x04
                        }
                        ElseIf (((Local0 & 0x80000000) == Zero))
                        {
                            PS0R = 0x02
                        }
                        ElseIf (((Local2 & 0x80000001) != One))
                        {
                            PS0R = 0x03
                        }
                        Else
                        {
                            PS0R = One
                        }
                    }
                }
            }
        }

        // Snapshot only: reading this does not wake or power down the GPU.
        Method (XPS0, 0, Serialized)
        {
            Return (PS0R)
        }

'''
assert 'XPS0' not in body
candidate=body.replace(original,new)
assert candidate.replace(new,original)==body
(P/'SSDT-ELSHGPU-power-candidate.dsl').write_text(candidate, encoding='ascii')
harness='''DefinitionBlock ("", "SSDT", 2, "ELISH", "PWRTEST", 1)
{
    Name (GMNC, Zero)
    Name (GSDV, Zero)
    Name (CXGD, Zero)
    Name (GAHB, Zero)
    Name (PS0R, Zero)
'''+new+'''
    Method (TST0, 0)
    {
        GMNC = Zero
        GSDV = Zero
        CXGD = 0x80000000
        GAHB = Zero
        _PS0 ()
        If ((XPS0 () == One) && (GAHB == One) && (GMNC == One) && (GSDV == One)) { Return (0xA000) }
        Return (Zero)
    }
    Method (TST1, 0)
    {
        CXGD = One
        GAHB = 0xA0
        _PS0 ()
        If ((XPS0 () == 0x02) && (GAHB == 0xA0)) { Return (0xA001) }
        Return (Zero)
    }
    Method (TST2, 0)
    {
        CXGD = 0xFFFFFFFF
        GAHB = 0xA0
        _PS0 ()
        If ((XPS0 () == 0x04) && (GAHB == 0xA0)) { Return (0xA002) }
        Return (Zero)
    }
    Method (TST3, 0)
    {
        CXGD = 0x80000000
        GAHB = 0x80000000
        _PS0 ()
        If ((XPS0 () == 0x03) && (GAHB == 0x80000001)) { Return (0xA003) }
        Return (Zero)
    }
}
'''
(P/'PowerTest.dsl').write_text(harness, encoding='ascii')
tool=R/'tools/dl/iaslzip'
for n in ('SSDT-ELSHGPU-power-candidate','PowerTest'):
 result=subprocess.run([str(tool/'iasl.exe'),'-p',n,n+'.dsl'],cwd=P,check=True)
raw=(P/'SSDT-ELSHGPU-power-candidate.aml').read_bytes()
assert raw[:4]==b'SSDT' and not sum(raw)%256
print('CANDIDATE_SHA256='+hashlib.sha256(raw).hexdigest())
res=subprocess.run([str(tool/'acpiexec.exe'),'-b',';'.join(f'execute TST{i}' for i in range(4)),'PowerTest.aml'],cwd=P,text=True,encoding='utf-8',errors='replace',capture_output=True,check=True)
log=res.stdout+res.stderr
(P/'aml-tests.log').write_text(log, encoding='utf-8')
tokens=re.findall(r'\[Integer\] = ([0-9A-Fa-f]+)',log)
assert [int(t,16) for t in tokens]==[0xa000,0xa001,0xa002,0xa003],log
print('PASS: ASL emulator: ready, CX timeout, invalid read, AHB timeout.')

