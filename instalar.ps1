# Instala o que faltar (Python 3 e ffmpeg, pelo winget), compila o aplicativo e cria o atalho na área de trabalho.
$ErrorActionPreference = 'Stop'
function Update-Caminho { $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User') }
function Find-Python {
    $p = Get-ChildItem "$env:LOCALAPPDATA\Programs\Python", $env:ProgramFiles -Directory -Filter 'Python3*' -ErrorAction SilentlyContinue | Where-Object { $_.Name -match '^Python3\d+$' -and (Test-Path "$($_.FullName)\python.exe") } | Sort-Object { [int]$_.Name.Substring(6) } | Select-Object -Last 1
    if ($p) { return "$($p.FullName)\python.exe" }
    Get-Command python.exe -All -ErrorAction SilentlyContinue | Where-Object { $_.Source -notlike '*WindowsApps*' } | Select-Object -First 1 -ExpandProperty Source
}
function Install-Pacote($id, $nome) {
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) { throw "Falta o $nome, e este Windows não tem o winget. Instale o $nome e rode de novo." }
    Write-Host "Instalando o $nome..."; winget install --id $id --exact --source winget; Update-Caminho
}
Update-Caminho
if (-not (Find-Python)) { Install-Pacote 'Python.Python.3.12' 'Python 3.12' }
if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) { Install-Pacote 'Gyan.FFmpeg' 'ffmpeg' }
$py = Find-Python
if (-not $py) { throw 'O Python não foi encontrado depois da instalação. Feche esta janela e rode de novo.' }
if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) { throw 'O ffmpeg não foi encontrado depois da instalação. Feche esta janela e rode de novo.' }
Write-Host "Python: $py"

if (Get-Process TelaNaTV -ErrorAction SilentlyContinue) { throw 'Feche o aplicativo Tela na TV (ícone perto do relógio > Sair) e rode de novo.' }
& "$PSScriptRoot\compilar.ps1"
if (-not (Test-Path "$PSScriptRoot\opcoes.txt")) { Copy-Item "$PSScriptRoot\opcoes.exemplo.txt" "$PSScriptRoot\opcoes.txt" }

$atalho = (New-Object -ComObject WScript.Shell).CreateShortcut("$([Environment]::GetFolderPath('Desktop'))\Transmitir tela para a TV.lnk")
$atalho.TargetPath = "$PSScriptRoot\TelaNaTV.exe"; $atalho.WorkingDirectory = $PSScriptRoot; $atalho.Save()
Write-Host 'Pronto. Ligue a TV e abra "Transmitir tela para a TV" na área de trabalho.'
