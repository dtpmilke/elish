#!/bin/bash
# Кладёт пак на планшет и (по желанию) запускает действие: ./pack2-push.sh [действие]
# Пример: ./pack2-push.sh status   |  ./pack2-push.sh baseline
cd /c/elish-pc
K="-o ConnectTimeout=8 -o HostKeyAlias=192.0.2.1 -i secrets/elish_ed25519"
IP=${IP:-$(powershell -NoProfile -Command '$r=@();1..254|%{$c=New-Object Net.Sockets.TcpClient;$r+=[pscustomobject]@{ip="192.0.1.$_";a=$c.BeginConnect("192.0.1.$_",22,$null,$null);c=$c}};Start-Sleep 2;$r|?{$_.c.Connected -and $_.ip -ne "192.0.2.1"}|%{$_.ip}' | tr -d '\r')}
[ -z "$IP" ] && { echo "планшет не найден в сети"; exit 1; }
echo "tablet=$IP"
ssh $K user@$IP 'mkdir C:\elish\pack2' >/dev/null 2>&1
D=work/dev/signed
scp $K work/dev/pack2/pack2.ps1 user@$IP:C:/elish/pack2/pack2.ps1 2>&1 | grep -v -i -E "quantum|store now|upgraded"
scp $K $D/elishnt.sys user@$IP:C:/elish/pack2/elishnt-r6.sys 2>&1 | grep -v -i -E "quantum|store now|upgraded"
scp $K $D/elishnt-r7.sys user@$IP:C:/elish/pack2/elishnt-r7.sys 2>&1 | grep -v -i -E "quantum|store now|upgraded"
scp $K $D/elishnt-r8.sys user@$IP:C:/elish/pack2/elishnt-r8.sys 2>&1 | grep -v -i -E "quantum|store now|upgraded"
scp $K $D/elishnt-r9.sys user@$IP:C:/elish/pack2/elishnt-r9.sys 2>&1 | grep -v -i -E "quantum|store now|upgraded"
scp $K $D/elishnt-r10.sys user@$IP:C:/elish/pack2/elishnt-r10.sys 2>&1 | grep -v -i -E "quantum|store now|upgraded"
scp $K $D/elishgpu.sys user@$IP:C:/elish/pack2/elishgpu-a.sys 2>&1 | grep -v -i -E "quantum|store now|upgraded"
scp $K $D/elishgpu-d.sys user@$IP:C:/elish/pack2/elishgpu-d.sys 2>&1 | grep -v -i -E "quantum|store now|upgraded"
[ -n "$1" ] && ssh $K user@$IP "powershell -NoProfile -ExecutionPolicy Bypass -Command \"& ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 C:\elish\pack2\pack2.ps1))) -Action $1\"" 2>&1 | grep -v -i -E "quantum|store now|upgraded"
