param(
    [ValidateSet('list', 'open', 'read', 'find', 'dump')]
    [string]$Mode = 'list',
    [string]$MatchB64 = '',
    [int]$ProcessId = 23336,
    [int]$Limit = 200
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes

$Match = ''
if ($MatchB64) {
    $Match = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($MatchB64))
}

function Get-Win {
    $root = [System.Windows.Automation.AutomationElement]::RootElement
    $cond = New-Object System.Windows.Automation.PropertyCondition(
        [System.Windows.Automation.AutomationElement]::ProcessIdProperty, $ProcessId)
    $w = $root.FindFirst([System.Windows.Automation.TreeScope]::Children, $cond)
    if ($null -eq $w) { throw "chrome window for pid $ProcessId not found" }
    return $w
}

function Get-All($el) {
    return $el.FindAll([System.Windows.Automation.TreeScope]::Descendants,
        [System.Windows.Automation.Condition]::TrueCondition)
}

function Get-Nm($e) {
    $n = $e.Current.Name
    if ($null -eq $n) { return '' }
    return ($n -replace "\s+", ' ').Trim()
}

$win = Get-Win
switch ($Mode) {
    'list' {
        foreach ($e in (Get-All $win)) {
            if ($e.Current.ControlType.ProgrammaticName -ne 'ControlType.Hyperlink') { continue }
            $n = Get-Nm $e
            if ($n.Length -gt 0) { $n }
        }
    }
    'open' {
        $hit = $null
        foreach ($e in (Get-All $win)) {
            if ($e.Current.ControlType.ProgrammaticName -ne 'ControlType.Hyperlink') { continue }
            if ((Get-Nm $e).StartsWith($Match)) { $hit = $e; break }
        }
        if ($null -eq $hit) { throw "no chat link starting with match" }
        'opening: ' + (Get-Nm $hit)
        $hit.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern).Invoke()
        Start-Sleep -Milliseconds 1800
        'opened'
    }
    'read' {
        $inHistory = $false
        $count = 0
        foreach ($e in (Get-All $win)) {
            $n = Get-Nm $e
            $ct = $e.Current.ControlType.ProgrammaticName -replace 'ControlType\.', ''
            if ($ct -eq 'Group' -and $n -eq 'Message history') { $inHistory = $true; continue }
            if ($ct -eq 'Group' -and $n -eq 'Chat list') { $inHistory = $false; continue }
            if (-not $inHistory) { continue }
            if ([string]::IsNullOrWhiteSpace($n)) { continue }
            if ($ct -in @('Text', 'Hyperlink', 'Button')) {
                if ($n.Length -gt 200) { $n = $n.Substring(0, 200) + '...' }
                '{0,-9} {1}' -f $ct, $n
                $count++
                if ($count -ge $Limit) { break }
            }
        }
        '--- lines: ' + $count
    }
    'find' {
        foreach ($e in (Get-All $win)) {
            $n = Get-Nm $e
            if ($n -and $n.Contains($Match)) {
                $ct = $e.Current.ControlType.ProgrammaticName -replace 'ControlType\.', ''
                $r = $e.Current.BoundingRectangle
                '{0,-10} @({1},{2}) {3}' -f $ct, [int]$r.X, [int]$r.Y, $n
            }
        }
    }
    'dump' {
        $i = 0
        foreach ($e in (Get-All $win)) {
            $i++
            if ($i -gt $Limit) { break }
            $n = Get-Nm $e
            if ([string]::IsNullOrWhiteSpace($n)) { continue }
            $ct = $e.Current.ControlType.ProgrammaticName -replace 'ControlType\.', ''
            $r = $e.Current.BoundingRectangle
            '{0,4} {1,-10} @({2},{3}) {4}' -f $i, $ct, [int]$r.X, [int]$r.Y,
                ($n.Substring(0, [Math]::Min(80, $n.Length)))
        }
    }
}
