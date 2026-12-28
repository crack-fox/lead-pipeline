$rows = Import-Csv .\scored.csv
$issues = @()
$valid = 0,10,20,30,40

if ($rows.Count -eq 0) { $issues += "File is empty" }

$dupes = $rows | Group-Object place_id | Where-Object Count -gt 1
if ($dupes) { $issues += "$($dupes.Count) duplicate place_ids" }

foreach ($r in $rows) {
    if ([string]::IsNullOrWhiteSpace($r.place_id)) { $issues += "Blank place_id"; continue }
    if ($r.partial_score -notmatch '^\d+$') { $issues += "$($r.place_id): non-numeric score"; continue }
    $s = [int]$r.partial_score
    if ($valid -notcontains $s) { $issues += "$($r.place_id): impossible score $s" }
    $hasSite = $r.has_site -eq 'True'
    if (-not $hasSite -and $s -lt 30) { $issues += "$($r.place_id): no site but score $s" }
    if ($hasSite -and $s -gt 20) { $issues += "$($r.place_id): has site but score $s" }
}

if (Test-Path .\scored_v2.csv) {
    foreach ($r in (Import-Csv .\scored_v2.csv)) {
        if ($r.score_v2_a -notmatch '^\d+$' -or [int]$r.score_v2_a -gt 70) {
            $issues += "$($r.place_id): invalid score_v2_a $($r.score_v2_a)"
        }
        if ($r.segment -notin @('A', 'B', '')) {
            $issues += "$($r.place_id): invalid segment $($r.segment)"
        }
    }
}

$dist = $rows | Group-Object partial_score | Sort-Object Name
$unique = ($dist | Measure-Object).Count
if ($rows.Count -ge 10 -and $unique -eq 1) { $issues += "All scores identical, likely a bug" }

"Rows: $($rows.Count)"
"Score distribution:"
$dist | ForEach-Object { "  $($_.Name): $($_.Count)" }
"No-site leads: $(($rows | Where-Object has_site -eq 'False').Count)"

if ($issues.Count -eq 0) {
    "PASS: no logic problems found"
    $rows | Sort-Object { [int]$_.partial_score } -Descending |
        Export-Csv .\scored_ranked.csv -NoTypeInformation
    "Wrote scored_ranked.csv"
} else {
    "FAIL: $($issues.Count) issues"
    $issues | Select-Object -First 20
}