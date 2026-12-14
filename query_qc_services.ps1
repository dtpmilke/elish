$services = @('qcsubsys', 'qcaud', 'qcauddev', 'qcadsp8250', 'qcaud8250', 'qcglink', 'qcpil')
$results = foreach ($s in $services) {
    $svc = Get-Service -Name $s -ErrorAction SilentlyContinue
    if ($svc) {
        [PSCustomObject]@{
            Name = $svc.Name
            DisplayName = $svc.DisplayName
            Status = $svc.Status
            StartType = $svc.StartType
        }
    } else {
        [PSCustomObject]@{
            Name = $s
            DisplayName = "NOT FOUND"
            Status = "NONE"
            StartType = "NONE"
        }
    }
}
$results | Format-Table -AutoSize
