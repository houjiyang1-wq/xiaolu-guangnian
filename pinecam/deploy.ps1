param(
    [Parameter(Mandatory = $true)]
    [string]$BoardIp
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot

ssh "root@$BoardIp" "mkdir -p /root/xiaolu"
if ($LASTEXITCODE -ne 0) {
    throw "无法通过 SSH 连接板子：$BoardIp"
}

scp -r "$repoRoot\memoir_context" "root@${BoardIp}:/root/xiaolu/"
if ($LASTEXITCODE -ne 0) {
    throw "上传 memoir_context 失败"
}

scp -r "$repoRoot\static" "root@${BoardIp}:/root/xiaolu/"
if ($LASTEXITCODE -ne 0) {
    throw "上传 static 失败"
}

scp -r "$repoRoot\pinecam" "root@${BoardIp}:/root/xiaolu/"
if ($LASTEXITCODE -ne 0) {
    throw "上传 pinecam 失败"
}

ssh "root@$BoardIp" "cd /root/xiaolu && python3 pinecam/setup_on_device.py"
if ($LASTEXITCODE -ne 0) {
    throw "板端安装失败"
}

Write-Host "部署完成。请在松果 CAM 上退出并重新打开 O5 Harness。"
