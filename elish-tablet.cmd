@echo off
if /I "%~1"=="status" goto status
if /I "%~1"=="hostname" goto name
echo Usage: elish-tablet hostname or elish-tablet status
exit /b 2
:name
ssh -o BatchMode=yes -o ConnectTimeout=8 -o StrictHostKeyChecking=yes -o UpdateHostKeys=no -o HostKeyAlias=192.0.2.1 -o UserKnownHostsFile=C:/elish-pc/secrets/known_hosts.elish -i C:/elish-pc/secrets/elish_ed25519 user@192.0.2.1 hostname
exit /b %errorlevel%
:status
type C:\elish-pc\shared-ssh\STATUS.txt
exit /b %errorlevel%

