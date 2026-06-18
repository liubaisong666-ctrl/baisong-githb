# ERP 上线收尾检查清单

> 注意：不要把数据库密码、`SECRET_KEY`、管理员密码写入本文件、提交记录、日志或聊天。

## 1. 密钥与账号轮换

- [ ] 已轮换 PostgreSQL 业务账号密码。
- [ ] 已更新 `C:\factory-app\app\.env.production` 中的 `DATABASE_URL`。
- [ ] 已轮换生产 `SECRET_KEY`。
- [ ] 已重启 `FactoryFastAPI` 并确认服务正常。
- [ ] 已修改默认 `admin` 密码。
- [ ] 已确认旧默认账号密码不可登录。

## 2. 域名访问

- [ ] DNSPod 已配置 `erp.dadouban.cn` A 记录到服务器公网 IP。
- [ ] DNSPod 已配置 `www.dadouban.cn` A 记录到服务器公网 IP。
- [ ] DNSPod 已配置 `dadouban.cn` A 记录到服务器公网 IP。
- [ ] `erp.dadouban.cn` 进入 ERP 登录页。
- [ ] `www.dadouban.cn` 显示官网占位页。
- [ ] `dadouban.cn` 301 跳转到 `www.dadouban.cn`。
- [ ] `www.dadouban.cn` 不再显示 ERP 登录页。

## 3. HTTPS 与自动续期

- [ ] 已用 win-acme 或同类工具申请免费证书。
- [ ] 证书覆盖 `erp.dadouban.cn`、`www.dadouban.cn`、`dadouban.cn`。
- [ ] Nginx 已切换到 HTTPS 配置。
- [ ] HTTP 自动跳转 HTTPS。
- [ ] 证书自动续期任务存在。
- [ ] 证书续期后会 reload Nginx。

## 4. 防火墙与安全组

- [ ] 腾讯云安全组仅开放 `80`、`443`。
- [ ] `3389` 仅对管理员固定 IP 开放；如暂时无法固定，已记录风险。
- [ ] 公网禁止访问 PostgreSQL `5432`。
- [ ] 公网禁止访问 FastAPI `8000`。
- [ ] Windows 防火墙规则与腾讯云安全组一致。

## 5. 自动备份

- [ ] 已配置 PostgreSQL 每日备份任务。
- [ ] 已配置 uploads 每日备份任务。
- [ ] 备份保留 30 天。
- [ ] 备份目录不在 Web 根目录下。
- [ ] 已确认最近一次备份文件生成成功。

## 6. 备份恢复测试

- [ ] 已在测试库或临时库恢复 PostgreSQL 备份。
- [ ] 已解压并核对 uploads 备份。
- [ ] 已确认恢复后的关键业务数据可读。
- [ ] 未覆盖生产库进行恢复测试。

## 7. 权限验收测试

- [ ] 未登录访问业务接口返回 401。
- [ ] Operator 不能查看利润。
- [ ] Operator 不能查看客户和供应商。
- [ ] Operator 不能删除单据。
- [ ] Admin 不能访问客户管理和供应商管理。
- [ ] Admin 不能修改 Owner 权限。
- [ ] 已验证导出权限。

## 8. 完整业务流程测试

- [ ] 新建草稿单据不影响库存、利润、应收应付。
- [ ] 已确认或已审核单据进入库存流水。
- [ ] 已审核单据不能直接修改。
- [ ] 作废单据正确回滚库存、利润、应收应付。
- [ ] 到付运费不进入利润成本。
- [ ] 第三方支付运费默认不进入利润成本。
- [ ] 我方支付运费进入销售费用。
- [ ] Excel 导出字段和中文显示正常。
- [ ] 上传文件只能通过授权接口访问。

## 9. 最终验收结果

- [ ] `http://erp.dadouban.cn` 可进入 ERP 登录页。
- [ ] `http://erp.dadouban.cn/api/health` 返回健康状态。
- [ ] `http://www.dadouban.cn` 显示官网占位页。
- [ ] `http://dadouban.cn` 301 跳转到 `http://www.dadouban.cn`。
- [ ] HTTPS 验收通过。
- [ ] 备份、恢复、权限、业务流程验收通过。

## 当前备注

- 本清单不记录任何密码或密钥。
- 官网占位页模板位于 `deploy/website/index.html`。
- HTTP Nginx 拆分域名模板位于 `deploy/nginx/factory-app.http.conf`。
- HTTPS Nginx 拆分域名模板位于 `deploy/nginx/factory-app.https.conf`。
