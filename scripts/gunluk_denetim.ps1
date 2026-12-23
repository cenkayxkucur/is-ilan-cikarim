# Günlük aktiflik denetimi (Windows Görev Zamanlayıcı bu betiği çalıştırır).
# Kayıt (bir kez, kullanıcı PowerShell'inde):
#   schtasks /Create /SC DAILY /ST 09:00 /TN "TR-JobIE gunluk denetim" /TR "powershell -NoProfile -ExecutionPolicy Bypass -File \"<proje>\scripts\gunluk_denetim.ps1\""
Set-Location (Split-Path -Parent $PSScriptRoot)
uv run python -m src.canli.denetle *>> "data\db\denetim.log"
