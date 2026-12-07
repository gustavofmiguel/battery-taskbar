# Gera dist\G703Battery.exe (sem janela de console).
# --noupx: executáveis comprimidos com UPX são bloqueados com frequência por antivírus.
Set-Location $PSScriptRoot
python -m PyInstaller --noconfirm --noconsole --onefile --noupx --name G703Battery --paths src run.py
