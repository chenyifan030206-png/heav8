param([string]$stage,[string]$parent)
$ErrorActionPreference='Stop'
$ref='refs/heads/codex/flow03'
$env:GIT_INDEX_FILE=Join-Path $env:TEMP ("mf-"+[guid]::NewGuid().ToString()+".index")
git read-tree $parent
if($LASTEXITCODE){throw 'read tree'}
$set=@()
foreach($folder in (Get-ChildItem ../../jobs/ -Directory -Filter 'CT*')){
 if($folder.Name -notmatch '^CT([0-9][0-9])(read|re|view)?$'){continue}
 $state=Get-Content "$($folder.FullName)/state.json" -Raw|ConvertFrom-Json
 if($state.state -in 'batch','queued','compile'){continue}
 foreach($file in (Get-ChildItem -LiteralPath $folder.FullName -File)){
  if($file.Name -in 'Build.java','batch.log','console.log','state.json','submitted.sha256','result.mph' -or ($file.Name -like 'Build*.mph' -and !(Test-Path -LiteralPath ($folder.FullName+'/result.mph')))){$set+=$file.FullName}
 }
}
if ($stage -eq "final"){$set+=(Get-ChildItem -File |Where-Object {$_.Name -notlike 'preview*' -and $_.Name -notlike 'temp_*'}).FullName}
else{$set+=(Get-Item build.py,cut.java.in,scope.md,subcells.py,patch.log).FullName}
git -c core.autocrlf=false add -f -- $set
if($LASTEXITCODE){throw 'add'}
$tree=git write-tree
if($LASTEXITCODE){throw 'tree'}
$diff=git diff --name-only --cached $parent
if(!$diff){throw 'no diff'}
foreach($item in $diff){if ($item -notmatch '^HEA63_Pilot_01_04_07/HEA63_Pilot/(jobs/CT\w+/|qa/Flow03/)'){throw $item}}
$commit=git commit-tree $tree -p $parent -m "VC4 single-track thermal flow study - $stage - HOLD"
if($LASTEXITCODE){throw 'commit'}
Write-Output "Commit $commit added $($diff.Count)"
git push origin "${commit}:$ref"
if ($LASTEXITCODE) {throw 'push'}
$remote=git ls-remote origin $ref
if(($remote -split '\s+')[0] -ne $commit){throw 'remote'}
Write-Output $remote

