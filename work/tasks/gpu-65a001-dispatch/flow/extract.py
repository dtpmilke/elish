import re
f = open(r'C:/elish-pc/work/tasks/gpu-invalidparam-20261111/trace/full.disasm.txt', encoding='utf-8', errors='replace')
lines = f.readlines()
start = None
for i,l in enumerate(lines):
    if l.startswith('1402ac3c0:'):
        start = i; break
# function end: next line with address matching previous function boundary heuristic - find next 'ret' then possible literal pool; just take until a line with address that is a new function start (gap) - simpler: 400 lines
body = lines[start:start+600]
out = open(r'C:/elish-pc/work/tasks/gpu-65a001-dispatch/flow/func-2ac3c0.txt','w')
out.writelines(body)
out.close()
# find indirect calls and rets within
for i,l in enumerate(body):
    if re.search(r'\bblr?\b', l) or '\tret' in l or 'blr\t' in l:
        print(i, l.rstrip())
