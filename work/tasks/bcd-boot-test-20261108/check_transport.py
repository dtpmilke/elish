from pathlib import Path
import socket,json,datetime
D=Path(__file__).resolve().parent
r=[]
for ip in ['169.254.230.211','192.0.2.1']:
 try:
  with socket.create_connection((ip,22),timeout=3) as s:
   s.settimeout(2)
   banner=s.recv(256).decode(errors='replace')
   r.append({'ip':ip,'port':22,'open':True,'banner':banner})
 except OSError as e:r.append({'ip':ip,'port':22,'open':False,'error':str(e)})
(D/'known-ssh-connectivity.json').write_text(json.dumps(r,indent=2))
print(json.dumps(r,indent=2))
text=Path('C:/kd/out.log').read_text(errors='replace')
print('KD_LAST_LINES\n'+'\n'.join(text.splitlines()[-16:]))
