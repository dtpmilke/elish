"""Compile the actual AddFilter and FinishRemoval bodies with host WDK types."""
import pathlib,re,subprocess
root=pathlib.Path(__file__).resolve().parents[1]
out=root/'filter-check'
out.mkdir(exist_ok=True)
src=(root/'src/elish_gpu0_filter.c').read_text(encoding='utf8')
parts=[]
for pattern in (r'typedef struct Gpu0Filter \{.*?\} Gpu0Filter;',r'static VOID FinishRemoval\(.*?\n}',r'static NTSTATUS AddFilter\(.*?\n}'):
    section,=re.findall(pattern,src,re.S)
    parts.append(section)
(out/'lifetime.inc').write_text('\n'.join(parts),encoding='ascii')
inc=r'C:\Program Files (x86)\Windows Kits\10\Include\10.0.26100.0'
vs=r'C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\Tools\VsDevCmd.bat'
cmd=fr'call "{vs}" -arch=x64 -host_arch=x64 && cl /nologo /std:c11 /W4 /WX /D_AMD64_ /external:W0 /external:I"{inc}\km" /external:I"{inc}\shared" /external:I"{inc}\um" /I. ..\tests\test_filter.c /Fe:filter.exe && filter.exe'
subprocess.run(cmd,cwd=out,shell=True,check=True)

