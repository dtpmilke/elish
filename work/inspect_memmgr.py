path = r'C:\elish-pc\data\xe\elish-gpu\ref\qcdxkm8250.sys'
with open(path, 'rb') as f:
    data = f.read()

pos = data.find(b'MemoryManager')
if pos == -1:
    pos = data.find('MemoryManager'.encode('utf-16le'))
    print('Found Unicode MemoryManager at offset:', hex(pos))
else:
    print('Found ASCII MemoryManager at offset:', hex(pos))

# Search surrounding 500 bytes
start = max(0, pos - 200)
end = min(len(data), pos + 400)
sub = data[start:end]
# Extract ascii & unicode
import re
print("Strings near MemoryManager:")
for s in re.findall(r'[A-Za-z0-9_]{3,40}', sub.decode('ascii', errors='ignore')):
    print(" ", s)
