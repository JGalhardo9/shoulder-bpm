# Liga, desliga e mostra o PostgreSQL local de desenvolvimento (só nesta máquina, localhost:5432).
# Uso:  .\scripts\banco-local.ps1 ligar | desligar | situacao
# O PostgreSQL fica em %USERPROFILE%\PostgreSQL17 (binários em pgsql\, dados em dados\), fora do projeto.
# Produção é SQL Server; este banco é só para desenvolver o schema bpm_lite.
param(
    [ValidateSet("ligar", "desligar", "situacao")]
    [string]$Acao = "situacao",
    [string]$Raiz = "$env:USERPROFILE\PostgreSQL17"
)

$pgCtl = Join-Path $Raiz "pgsql\bin\pg_ctl.exe"
$dados = Join-Path $Raiz "dados"
$log = Join-Path $Raiz "postgres.log"

if (-not (Test-Path $pgCtl)) {
    Write-Error "PostgreSQL não encontrado em $Raiz"
    exit 1
}

switch ($Acao) {
    "ligar" {
        # em outra janela, escondida: o banco continua ligado depois que este terminal fecha
        Start-Process -FilePath $pgCtl -ArgumentList "-D", "`"$dados`"", "-l", "`"$log`"", "start" -WindowStyle Hidden
        Start-Sleep -Seconds 3
        & $pgCtl -D $dados status
    }
    "desligar" { & $pgCtl -D $dados stop -m fast }
    "situacao" { & $pgCtl -D $dados status }
}
