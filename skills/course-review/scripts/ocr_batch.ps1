param([Parameter(Mandatory=$true)][string]$InputDirectory, [Parameter(Mandatory=$true)][string]$OutputDirectory)
$ErrorActionPreference='Stop'
$taskInput=(Resolve-Path -LiteralPath $InputDirectory).Path
$taskOutput=[System.IO.Path]::GetFullPath($OutputDirectory)
[System.IO.Directory]::CreateDirectory($taskOutput) | Out-Null
$singleScript=Get-Content -LiteralPath (Join-Path $PSScriptRoot 'ocr_images.ps1') -Raw
$runner=[scriptblock]::Create($singleScript)
$files=@(Get-ChildItem -LiteralPath $taskInput -File -Filter '*.png')
$count=0
$failures=@()
foreach($file in $files) {
    $destination=Join-Path $taskOutput ($file.BaseName+'.json')
    if(Test-Path -LiteralPath $destination) { $count++; continue }
    try { & $runner -ImagePath $file.FullName -OutputPath $destination; $count++ }
    catch { $failures+=@{file=$file.Name;error_class=$_.Exception.GetType().Name} }
}
@{completed=$count;total=$files.Count;failures=$failures;directory=$taskOutput} | ConvertTo-Json -Depth 4
