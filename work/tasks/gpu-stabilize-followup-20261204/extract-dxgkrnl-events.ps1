param(
    [Parameter(Mandatory)][string]$Etl,
    [Parameter(Mandatory)][string]$Output,
    [ValidateRange(1,5000000)][int]$MaxEvents = 1000000
)
$ErrorActionPreference = 'Stop'
if (Test-Path -LiteralPath $Output) { throw "Output already exists: $Output" }
$ids = @(175,176,177,178,180,540)
$writer = [IO.StreamWriter]::new($Output, $false, [Text.Encoding]::UTF8)
$seen = 0
$matched = 0
try {
    Get-WinEvent -Path $Etl -Oldest -MaxEvents $MaxEvents | ForEach-Object {
        $seen++
        if ($_.ProviderName -eq 'Microsoft-Windows-DxgKrnl' -and $_.Id -in $ids) {
            $values = @($_.Properties | ForEach-Object Value)
            $row = [ordered]@{
                At = $_.TimeCreated.ToString('o')
                Id = $_.Id
                Pid = $_.ProcessId
                Tid = $_.ThreadId
                Props = $values
            }
            $writer.WriteLine(($row | ConvertTo-Json -Compress -Depth 4))
            $matched++
        }
    }
    $writer.WriteLine((([ordered]@{Status='DONE'; Seen=$seen; Matched=$matched} | ConvertTo-Json -Compress)))
}
finally {
    $writer.Dispose()
}
