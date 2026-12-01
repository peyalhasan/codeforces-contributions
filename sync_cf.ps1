param(
    [string]$Handle = "PeyalHasan",
    [bool]$OnlyAccepted = $true
)

$ErrorActionPreference = "Stop"
$LogFile = Join-Path $PSScriptRoot "submissions.log"

$seenIds = [System.Collections.Generic.HashSet[long]]::new()
if (Test-Path $LogFile) {
    foreach ($line in Get-Content $LogFile -Encoding UTF8) {
        if ($line.Trim()) {
            $idPart = ($line -split " \| ", 2)[0]
            [void]$seenIds.Add([long]$idPart)
        }
    }
}

$url = "https://codeforces.com/api/user.status?handle=$Handle"
$data = Invoke-RestMethod -Uri $url -TimeoutSec 30
if ($data.status -ne "OK") {
    throw "Codeforces API error: $($data | ConvertTo-Json -Compress)"
}

$submissions = @($data.result)
[array]::Reverse($submissions)

$created = 0
$prevAuthorDate = $env:GIT_AUTHOR_DATE
$prevCommitterDate = $env:GIT_COMMITTER_DATE

try {
    foreach ($sub in $submissions) {
        if ($OnlyAccepted -and $sub.verdict -ne "OK") {
            continue
        }
        $subId = [long]$sub.id
        if ($seenIds.Contains($subId)) {
            continue
        }

        $isoDate = [DateTimeOffset]::FromUnixTimeSeconds([long]$sub.creationTimeSeconds).UtcDateTime.ToString("yyyy-MM-ddTHH:mm:ssZ")
        $contestId = if ($null -ne $sub.problem.contestId) { $sub.problem.contestId } else { "?" }
        $index = if ($null -ne $sub.problem.index) { $sub.problem.index } else { "" }
        $name = if ($null -ne $sub.problem.name) { $sub.problem.name } else { "Unknown" }
        $probLabel = "$contestId$index - $name"
        $verdict = if ($null -ne $sub.verdict) { $sub.verdict } else { "UNKNOWN" }

        Add-Content -Path $LogFile -Value "$subId | $isoDate | $verdict | $probLabel" -Encoding UTF8

        $env:GIT_AUTHOR_DATE = $isoDate
        $env:GIT_COMMITTER_DATE = $isoDate

        git -C $PSScriptRoot add "submissions.log"
        if ($LASTEXITCODE -ne 0) { throw "git add failed" }

        git -C $PSScriptRoot commit -m "CF: $probLabel ($verdict)" | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "git commit failed" }

        [void]$seenIds.Add($subId)
        $created++
    }
}
finally {
    $env:GIT_AUTHOR_DATE = $prevAuthorDate
    $env:GIT_COMMITTER_DATE = $prevCommitterDate
}

Write-Output "Created $created commits."
