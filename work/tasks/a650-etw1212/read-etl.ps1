param([Parameter(Mandatory)][string]$Path)
$ErrorActionPreference='Stop'
$pending=@{}
$matched=0
Get-WinEvent -Path (Resolve-Path -LiteralPath $Path).Path -Oldest | ForEach-Object {
    $event=$_
    if($event.ProviderId -eq '802ec45a-1e99-4b83-9920-87c98277ba9d' -and $event.Id -in 138,139){
        $xml=[xml]$event.ToXml()
        $data=@{}
        foreach($item in $xml.Event.EventData.Data){$data[$item.Name]=$item.InnerText}
        if(!$data.MiniportContext -or !$data.ContainsKey('Status')){throw 'Unexpected event schema'}
        $key="$($event.ThreadId)/$($data.MiniportContext)"
        if($event.Id -eq 138){
            if($pending.ContainsKey($key)){throw "Ambiguous start $key"}
            $pending[$key]=$event.TimeCreated
        }elseif($pending.ContainsKey($key)){
            $elapsed=($event.TimeCreated-$pending[$key]).TotalMilliseconds
            if($elapsed -lt 0){throw 'Unordered events'}
            "start=$($pending[$key].ToUniversalTime().ToString('o')) thread/context=$key ms=$elapsed status=0x$('{0:X8}' -f [uint32]$data.Status)"
            $pending.Remove($key)
            $matched++
        }else{"Unmatched stop $key"}
    }
}
"pairs=$matched pending=$($pending.Count)"
