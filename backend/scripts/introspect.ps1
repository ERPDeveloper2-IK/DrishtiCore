param()
Set-Location -Path (Join-Path $PSScriptRoot "..")
python -m scripts.introspect_schema
