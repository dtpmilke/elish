param([ValidateSet('query-status', 'stop', 'system_powerdown', 'quit', 'screendump')][string]$Command,[switch]$VirtioDisplay)
$ErrorActionPreference = 'Stop'
$target = @(Get-CimInstance Win32_Process -Filter "Name='qemu-system-x86_64.exe'" | Where-Object {
    $_.ExecutablePath -eq (Join-Path $PSScriptRoot 'runtime\qemu-system-x86_64.exe') -and
    $_.CommandLine -like '*path=ElishA6xxQemuSmoke *' -and $_.CommandLine -like '*tcp:127.0.0.1:47219,*'
})
if ($target.Count -ne 1) { throw 'The dedicated lab QMP peer was not identified.' }
$client = [Net.Sockets.TcpClient]::new()
try {
    $connecting = $client.ConnectAsync('127.0.0.1', 47219)
    if (-not $connecting.Wait(4000)) { throw 'Lab QMP connection timed out.' }
    $stream = $client.GetStream()
    $reader = [IO.StreamReader]::new($stream)
    $writer = [IO.StreamWriter]::new($stream)
    $writer.AutoFlush = $true
    function Read-Response {
        $task = $reader.ReadLineAsync()
        if (-not $task.Wait(6000)) { throw 'QMP response timed out.' }
        $task.Result | ConvertFrom-Json
    }
    if (-not (Read-Response).QMP) { throw 'Unexpected QMP peer.' }
    $writer.WriteLine('{"execute":"qmp_capabilities"}')
    $accepted = Read-Response
    if ($accepted.error) { throw $accepted.error.desc }
    $request = @{ execute = $Command }
    if ($Command -eq 'screendump') {
        $request.arguments = @{ filename = (Join-Path $PSScriptRoot 'guest-screen.ppm') }
        if ($VirtioDisplay) {
            if ($target[0].CommandLine -notmatch 'id=elish-vio') { throw 'VirtIO scanout target not found.' }
            $request.arguments.device = 'elish-vio'
            $request.arguments.head = 0
            $request.arguments.filename = Join-Path $PSScriptRoot 'virtio-display\scanout.ppm'
        }
    }
    $writer.WriteLine(($request | ConvertTo-Json -Compress))
    do { $response = Read-Response } while ($response.event -and $response.event -ne 'SHUTDOWN')
    $response | ConvertTo-Json -Depth 5
} finally {
    $client.Dispose()
}
