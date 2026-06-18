# 大豆加工贸易进销存与利润核算系统 V2.0

本项目是一个可本地运行、也预留云端部署能力的网页系统，用于管理大豆采购入库、一次加工、榨油/压饼、库存流水、销售、退货、客户/供应商、费用、应收应付、利润报表和批次追踪。

## 技术栈

- 前端：React + Vite + TypeScript + Ant Design
- 后端：Python FastAPI + SQLAlchemy
- 数据库：本地默认 SQLite，云端可配置 PostgreSQL
- 导出：Excel `.xlsx`
- 文件：磅单图片本地上传到 `data/uploads/`

## 本地运行

### 1. 安装后端依赖

```powershell
python -m pip install -r requirements.txt
```

如果你的电脑没有 Python，请先安装 Python 3.11 或更高版本。

### 2. 初始化示例数据

```powershell
python -m backend.app.seed
```

这会创建 SQLite 数据库：

```text
data/soy_inventory.db
```

默认登录账号：

```text
Owner 账号：admin / admin123（首次登录必须修改密码）
Operator 示例账号：operator / operator123（仅 seed 示例数据创建）
```

### 3. 启动后端

```powershell
python -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

后端接口地址：

```text
http://127.0.0.1:8000
```

API 文档：

```text
http://127.0.0.1:8000/docs
```

### 4. 启动前端

```powershell
cd frontend
npm install
npm run dev
```

前端访问：

```text
http://127.0.0.1:5173
```

## 已实现模块

- 首页仪表盘
- 登录入口和用户基础表
- 入库管理
- 加工管理
- 榨油/压饼管理
- 自动库存
- 库存流水
- 销售管理
- 客户退货
- 客户管理
- 供应商管理
- 费用管理
- 收付款记录
- 应收应付汇总
- 利润报表
- 批次追踪
- 异常提醒
- 修改记录
- Excel 导出
- 一键全量导出
- 磅单图片上传
- OCR 磅单识别接口预留

## 关键业务规则

- 入库批次号自动生成：`RKYYYYMMDD001`
- 加工单号自动生成：`JGYYYYMMDD001`
- 销售单号自动生成：`XSYYYYMMDD001`
- 入库金额 = `净重/吨数 × 原料单价`
- 加工费 = `投入吨数 × 每吨加工费`
- 损耗 = `投入吨数 - 各产品产出合计`
- 销售金额 = `销售吨数 × 销售单价`
- 未收金额 = `销售金额 - 已收金额`
- 不允许加工投入超过对应原料库存
- 不允许销售超过对应批次产品库存
- 草稿不影响库存，已确认/已审核才进入库存流水
- 已审核单据不能直接删除，需要先反审核或作废
- 客户退货会增加库存，并冲回应收和利润
- 销售结算金额支持质量扣款、水分扣款、少吨补差、价格补差、折价、抹零和其他调整
- 修改和删除会写入 `audit_logs`

## 云端数据库配置

本地开发默认使用 SQLite。云端部署时设置环境变量：

```powershell
$env:DATABASE_URL="postgresql://user:password@host:5432/soy_inventory"
$env:SECRET_KEY="请换成一段足够长的随机密钥"
```

然后正常启动后端即可。

## 验证命令

后端测试：

```powershell
python -m pytest backend/tests -q
```

前端构建：

```powershell
cd frontend
npm run build
```

## 重要文件

- 后端入口：`backend/app/main.py`
- 业务规则：`backend/app/services.py`
- 数据模型：`backend/app/models.py`
- 示例数据：`backend/app/seed.py`
- 前端入口：`frontend/src/App.tsx`
- 通用表格表单：`frontend/src/components/EntityPage.tsx`
- 数据库说明：`docs/DATABASE_SCHEMA.md`
- 升级建议：`docs/UPGRADE_SUGGESTIONS.md`
- V1.6/V2.0 升级说明：`docs/V2_UPGRADE_NOTES.md`
