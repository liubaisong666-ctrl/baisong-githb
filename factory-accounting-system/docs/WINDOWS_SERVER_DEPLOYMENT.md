# Windows Server 部署文档

本文档用于在 Windows Server 上部署本系统，目标是优先保证上线运行。

推荐架构：

```text
浏览器
  -> HTTPS 443
  -> Nginx Windows 服务
     -> React 静态文件 C:\factory-app\frontend-dist
     -> /api 反向代理到 FastAPI 127.0.0.1:8000
        -> PostgreSQL 127.0.0.1:5432
```

## 1. 服务器准备

服务器配置：

- Windows Server
- 4 核 CPU
- 4G 内存
- 60G SSD
- 5M 带宽

建议目录：

```powershell
New-Item -ItemType Directory -Force C:\factory-app
New-Item -ItemType Directory -Force C:\factory-app\logs
New-Item -ItemType Directory -Force C:\factory-app\frontend-dist
New-Item -ItemType Directory -Force C:\backups\soy_inventory\db
New-Item -ItemType Directory -Force C:\backups\soy_inventory\uploads
New-Item -ItemType Directory -Force C:\nginx
```

开放防火墙端口：

```powershell
New-NetFirewallRule -DisplayName "Factory App HTTP 80" -Direction Inbound -Protocol TCP -LocalPort 80 -Action Allow
New-NetFirewallRule -DisplayName "Factory App HTTPS 443" -Direction Inbound -Protocol TCP -LocalPort 443 -Action Allow
```

## 2. Docker Desktop 安装方案

不建议把 Docker Desktop 用作 Windows Server 生产部署方案。

原因：

- Docker Desktop 主要面向 Windows 客户端系统，不是 Windows Server 生产服务方案。
- Windows Server 上长期运行会依赖桌面会话、WSL2 或 Hyper-V，重启恢复和资源占用不如 Windows 服务稳定。
- 本服务器只有 4G 内存，Docker Desktop 会增加额外内存压力。

如必须临时测试 Docker Desktop：

1. 确认 Windows Server 是带桌面的版本。
2. 启用 Hyper-V 和 Containers。
3. 安装 Docker Desktop for Windows。
4. 重启服务器并登录桌面用户。
5. 启动 Docker Desktop 后再运行容器。

生产上线采用本文档后续的 Windows 原生服务部署方案。

## 3. PostgreSQL 安装方案

安装 PostgreSQL Windows x64，建议版本 16 或 17。

推荐配置：

- 安装目录：`C:\Program Files\PostgreSQL\16`
- 数据目录：`C:\PostgreSQL\data`
- 端口：`5432`
- 仅本机监听：`127.0.0.1`

创建数据库和用户：

```powershell
& "C:\Program Files\PostgreSQL\16\bin\psql.exe" -U postgres
```

进入 psql 后执行：

```sql
CREATE DATABASE soy_inventory;
CREATE USER soy_user WITH PASSWORD '请替换为强密码';
GRANT ALL PRIVILEGES ON DATABASE soy_inventory TO soy_user;
\c soy_inventory
GRANT ALL ON SCHEMA public TO soy_user;
ALTER SCHEMA public OWNER TO soy_user;
```

编辑 `postgresql.conf`：

```conf
listen_addresses = 'localhost'
port = 5432
```

确认 `pg_hba.conf` 包含本机访问：

```conf
host    all    all    127.0.0.1/32    scram-sha-256
```

重启 PostgreSQL 服务。

## 4. FastAPI 部署方案

安装 Python 3.11 或 3.12 x64。

假设代码放在：

```text
C:\factory-app\app
```

安装依赖：

```powershell
cd C:\factory-app\app
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\pip.exe install -r requirements.txt
```

创建生产环境变量文件：

```text
C:\factory-app\app\.env.production
```

内容示例：

```env
DATABASE_URL=postgresql://soy_user:请替换为强密码@127.0.0.1:5432/soy_inventory
SECRET_KEY=请替换为至少32位随机字符串
CORS_ORIGINS=https://your-domain.com
UPLOAD_DIR=C:\factory-app\app\data\uploads
ENVIRONMENT=production
DEBUG=false
TOKEN_TTL_SECONDS=604800
```

首次启动前可执行初始化示例数据：

```powershell
cd C:\factory-app\app
.\.venv\Scripts\python.exe -m backend.app.seed
```

手动测试后端：

```powershell
cd C:\factory-app\app
powershell.exe -ExecutionPolicy Bypass -File .\scripts\run_fastapi_production.ps1
```

访问：

```text
http://127.0.0.1:8000/api/health
```

### 注册 FastAPI 为 Windows 服务

安装 NSSM 后执行：

```powershell
cd C:\factory-app\app
nssm install FactoryFastAPI powershell.exe
nssm set FactoryFastAPI AppParameters "-ExecutionPolicy Bypass -File C:\factory-app\app\scripts\run_fastapi_production.ps1"
nssm set FactoryFastAPI AppDirectory C:\factory-app\app
nssm set FactoryFastAPI AppStdout C:\factory-app\logs\fastapi-out.log
nssm set FactoryFastAPI AppStderr C:\factory-app\logs\fastapi-error.log
nssm set FactoryFastAPI Start SERVICE_AUTO_START
nssm start FactoryFastAPI
```

常用命令：

```powershell
nssm restart FactoryFastAPI
nssm status FactoryFastAPI
```

## 5. React 部署方案

安装 Node.js LTS。

构建并发布前端：

```powershell
cd C:\factory-app\app
powershell.exe -ExecutionPolicy Bypass -File .\scripts\publish_react.ps1 -TargetDir C:\factory-app\frontend-dist
```

生产模式默认使用同域 `/api`，不需要单独配置 `VITE_API_BASE`。

## 6. Nginx 配置方案

下载 Windows 版 Nginx，解压到：

```text
C:\nginx
```

复制配置模板：

```powershell
Copy-Item C:\factory-app\app\deploy\nginx\factory-app.http.conf C:\nginx\conf\nginx.conf -Force
```

编辑 `C:\nginx\conf\nginx.conf`，把 `your-domain.com` 替换为正式域名。

测试配置：

```powershell
cd C:\nginx
.\nginx.exe -t
```

注册 Nginx 服务：

```powershell
nssm install Nginx C:\nginx\nginx.exe
nssm set Nginx AppDirectory C:\nginx
nssm set Nginx AppStdout C:\factory-app\logs\nginx-service-out.log
nssm set Nginx AppStderr C:\factory-app\logs\nginx-service-error.log
nssm set Nginx Start SERVICE_AUTO_START
nssm start Nginx
```

验证：

```text
http://your-domain.com
http://your-domain.com/api/health
```

## 7. HTTPS 配置方案

推荐使用 win-acme 申请 Let's Encrypt 证书。

前提：

- 域名 A 记录已经指向服务器公网 IP。
- 80 和 443 端口已经开放。
- Nginx HTTP 已经可访问。

申请证书时建议选择：

- Source：Manual input
- Host：`your-domain.com`
- Validation：HTTP-01
- Store：PEM files
- PEM path：`C:\nginx\certs`

申请成功后复制 HTTPS 模板：

```powershell
Copy-Item C:\factory-app\app\deploy\nginx\factory-app.https.conf C:\nginx\conf\nginx.conf -Force
```

编辑：

- `server_name your-domain.com`
- `ssl_certificate`
- `ssl_certificate_key`

测试并重载：

```powershell
cd C:\nginx
.\nginx.exe -t
.\nginx.exe -s reload
```

win-acme 会自动创建续期计划任务。证书续期后建议执行：

```powershell
C:\nginx\nginx.exe -s reload
```

## 8. 自动备份方案

数据库备份：

```powershell
cd C:\factory-app\app
powershell.exe -ExecutionPolicy Bypass -File .\scripts\backup_postgres.ps1 `
  -DatabaseUrl "postgresql://soy_user:请替换为强密码@127.0.0.1:5432/soy_inventory" `
  -PgDumpPath "C:\Program Files\PostgreSQL\16\bin\pg_dump.exe" `
  -BackupRoot "C:\backups\soy_inventory\db" `
  -RetentionDays 30
```

上传文件备份：

```powershell
cd C:\factory-app\app
powershell.exe -ExecutionPolicy Bypass -File .\scripts\backup_uploads.ps1 `
  -UploadDir "C:\factory-app\app\data\uploads" `
  -BackupRoot "C:\backups\soy_inventory\uploads" `
  -RetentionDays 30
```

创建每日计划任务：

```powershell
cd C:\factory-app\app
powershell.exe -ExecutionPolicy Bypass -File .\scripts\install_backup_tasks.ps1 `
  -ProjectRoot C:\factory-app\app `
  -DatabaseUrl "postgresql://soy_user:请替换为强密码@127.0.0.1:5432/soy_inventory" `
  -UploadDir "C:\factory-app\app\data\uploads" `
  -PgDumpPath "C:\Program Files\PostgreSQL\16\bin\pg_dump.exe"
```

建议每周把 `C:\backups\soy_inventory` 复制到其他磁盘或云存储，避免服务器硬盘故障导致备份同时丢失。

## 9. 上线检查

上线前必须完成：

- 已修改默认密码 `admin / admin123`。
- `SECRET_KEY` 已替换为强随机字符串。
- `DATABASE_URL` 指向 PostgreSQL，不再使用 SQLite。
- `CORS_ORIGINS` 是正式域名。
- Nginx 能访问首页和 `/api/health`。
- HTTPS 证书正常。
- FastAPI 和 Nginx 都是 Windows 服务，重启后自动恢复。
- 数据库和上传文件备份任务已创建。
- 已做一次备份恢复演练。

重启服务器后验证：

```powershell
nssm status FactoryFastAPI
nssm status Nginx
```

浏览器访问：

```text
https://your-domain.com
https://your-domain.com/api/health
```

## 10. 常见故障

### 首页能打开，但接口 502

检查 FastAPI 服务：

```powershell
nssm status FactoryFastAPI
Get-Content C:\factory-app\logs\fastapi-error.log -Tail 100
```

### 登录失败或启动失败

检查 `.env.production`：

- `SECRET_KEY` 是否已设置。
- `DATABASE_URL` 密码是否正确。
- PostgreSQL 服务是否启动。

### 刷新页面 404

确认 Nginx 配置里有：

```nginx
try_files $uri $uri/ /index.html;
```

### 上传图片失败

检查：

- `UPLOAD_DIR` 是否存在。
- FastAPI 服务账号是否有目录写入权限。
- Nginx `/api/` 代理是否正常。

