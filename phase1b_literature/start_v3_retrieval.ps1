param([switch] $StatusOnly)
$ErrorActionPreference = 'Stop'
$variables = 'OPENALEX_API_KEY','UNPAYWALL_EMAIL','ELSEVIER_API_KEY','ELSEVIER_INST_TOKEN'
if ($StatusOnly) {
    foreach ($name in $variables) {
        '{0}={1}' -f $name, [bool][Environment]::GetEnvironmentVariable($name, 'Process')
    }
    return
}

function Set-TaskCredential([string] $Name, [string] $Prompt) {
    if ([Environment]::GetEnvironmentVariable($Name, 'Process')) { return }
    $secure = Read-Host "$Prompt (Enter to skip)" -AsSecureString
    if ($secure.Length -eq 0) {
        $secure.Dispose()
        return
    }
    $buffer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
    try {
        [Environment]::SetEnvironmentVariable(
            $Name, [Runtime.InteropServices.Marshal]::PtrToStringBSTR($buffer), 'Process')
    } finally {
        [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($buffer)
        $secure.Dispose()
    }
}

$original = @{}
foreach ($name in $variables) { $original[$name] = [Environment]::GetEnvironmentVariable($name, 'Process') }
try {
    Write-Host 'OpenAlex account: https://openalex.org/settings/api'
    Set-TaskCredential OPENALEX_API_KEY 'OpenAlex free API key'
    Set-TaskCredential UNPAYWALL_EMAIL 'Your email for Unpaywall'
    Write-Host 'Elsevier developer portal: https://dev.elsevier.com/'
    Set-TaskCredential ELSEVIER_API_KEY 'Elsevier API key'
    if ([Environment]::GetEnvironmentVariable('ELSEVIER_API_KEY', 'Process')) {
        Set-TaskCredential ELSEVIER_INST_TOKEN 'Optional institution-issued Elsevier token'
    }
    $python = Join-Path $PSScriptRoot '_local/venv/Scripts/python.exe'
    $entry = Join-Path $PSScriptRoot 'literature_fetch.py'
    $eligible = Join-Path $PSScriptRoot 'oa_eligible_dois.txt'
    if ([Environment]::GetEnvironmentVariable('OPENALEX_API_KEY', 'Process') -and (Test-Path -LiteralPath $eligible)) {
        & $python $entry --mode openalex --input $eligible
        if ($LASTEXITCODE -ne 0) { Write-Warning 'OpenAlex pass did not finish. Continuing independent channels.' }
    }
    & $python $entry --mode auto --openalex-content-limit 0
    if ($LASTEXITCODE -ne 0) { throw 'The retrieval process did not finish. Consult the local attempt log.' }
} finally {
    foreach ($name in $variables) { [Environment]::SetEnvironmentVariable($name, $original[$name], 'Process') }
}
