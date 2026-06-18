# SoyMaster AI V1

## 最重要：双接口架构

系统分成两个接口，不要混用一个 Key：

- AI模型接口，也就是“大脑”：分析客户、判断精准度、客户评分、生成开发信和微信/电话话术。
- 搜索引擎接口，也就是“眼睛”：联网搜索客户、公司官网、联系方式、采购信息、B2B网站和百度结果。

登录后进入「接口设置」，分别配置：

```text
AI_API_KEY=
AI_BASE_URL=
AI_MODEL_NAME=

SEARCH_PROVIDER=qianfan
SEARCH_API_KEY=
```

请不要把 API Key 发到聊天里，只粘贴在你本机软件的设置页面或本机 `.env` 文件里。

大豆行业AI自动获客销售系统 V1。这个版本用于本地电脑浏览器使用，也适配手机浏览器。

## 这个系统能做什么

- 登录系统，默认账号 `admin`，默认密码 `admin123`
- 手动新增客户线索
- Excel/CSV 导入客户线索
- 输入公开网页 URL，提取公开页面中的企业信息
- 使用 OpenAI-Compatible API 判断客户是否真实需要大豆、豆瓣、脱皮豆瓣、40-45蛋白豆瓣，并分级：S/A/B/C/D
- 生成微信、电话、短信、邮件销售话术
- 记录客户跟进情况
- 在老板驾驶舱查看重点客户和统计数据

## 重要合规边界

V1 只做公开网页和用户自己导入的数据，不做非法爬虫，不绕过验证码，不登录第三方平台抓隐私数据，不自动加微信或自动私信。

## 第一次使用前需要安装 Docker

1. 打开 Docker 官网下载安装 Docker Desktop：
   https://www.docker.com/products/docker-desktop/
2. 安装完成后重启电脑。
3. 打开 Docker Desktop，等它显示正在运行。

## 启动项目

在项目目录打开终端，执行：

```bash
docker compose up --build
```

第一次启动会下载依赖和镜像，时间会比较久。看到服务启动后，打开浏览器：

```text
http://localhost
```

后端健康检查地址：

```text
http://localhost/api/health
```

## 登录系统

默认账号：

```text
admin
```

默认密码：

```text
admin123
```

## 配置 AI 模型接口

1. 登录后进入「接口设置」。
2. 在「AI模型设置（大脑）」里填写 `AI_API_KEY`、`AI_BASE_URL`、`AI_MODEL_NAME`。
3. 支持 OpenAI-Compatible API，包括 OpenAI 官方、DeepSeek、OpenRouter、OneAPI、淘宝/第三方中转站、硅基流动等。
4. 常见 Base URL：

```text
OpenAI: https://api.openai.com/v1
DeepSeek: https://api.deepseek.com
OpenRouter: https://openrouter.ai/api/v1
第三方中转站: 填平台提供的 OpenAI-Compatible Base URL
```

5. 点击「测试AI连接」。测试成功后，AI评分、AI话术、微信话术就可以用了。

`.env` 示例：

```text
AI_API_KEY=你的模型平台Key
AI_BASE_URL=平台提供的OpenAI兼容地址
AI_MODEL_NAME=平台支持的模型名
```

测试连接失败时，页面会尽量说清楚原因：Key无效、Base URL错误、模型名错误、余额不足、中转站不兼容OpenAI格式、网络连接失败。

## 配置搜索引擎接口

自动找客户必须配置搜索引擎接口。默认优先支持百度千帆 AI 搜索。

```text
SEARCH_PROVIDER=qianfan
SEARCH_API_KEY=你的百度千帆 API Key
```

进入「接口设置」里的「搜索引擎设置（眼睛）」，选择 `百度千帆（推荐）`，粘贴 `SEARCH_API_KEY`，点击「测试搜索连接」。

备用扩展仍保留：SerpAPI、Tavily、Bing Search API、Brave Search API、Exa。

如果搜索 API 没配置，自动找客户会明确提示：搜索引擎API未配置，无法联网找客户。

如果 AI API 没配置，系统会明确提示：AI模型API未配置，无法分析客户。

## 导入客户

进入「导入客户」，选择 Excel 或 CSV 文件。

系统会尽量自动识别这些字段：

- 企业名称
- 联系人
- 电话
- 微信
- 邮箱
- 省份
- 城市
- 地址
- 主营业务
- 客户类型

导入后可以点击「批量AI评分」。

## 公开网页采集

进入「公开网页采集」，输入一个公开网页 URL。

系统会尝试提取：

- 企业名称
- 电话
- 邮箱
- 地址
- 业务关键词
- 网页正文摘要

注意：这里只适合少量手动 URL，不是全网爬虫。

## AI评分

进入「客户管理」或「客户详情」，点击「AI评分」。

AI会返回：

- 分数
- 等级
- 行业匹配
- 采购可能性
- 企业真实性
- 联系方式完整度
- 评分原因
- 推荐下一步动作

## 生成销售话术

进入「AI话术」或「客户详情」，选择客户和场景。

支持场景：

- 首次开发
- 电话沟通
- 报价跟进
- 样品寄送
- 二次跟进
- 老客户维护

系统会生成微信、电话、短信、邮件和跟进话术。

## 常见问题

### 打不开 http://localhost

先确认 Docker Desktop 已经启动，然后重新执行：

```bash
docker compose up --build
```

### AI评分失败

通常是没有配置 OpenAI API Key，或者 API Key 无效。请进入「系统设置」重新保存。

### 80端口被占用

如果电脑上已有软件占用了 80 端口，可以把 `docker-compose.yml` 里的：

```text
"80:80"
```

改成：

```text
"8080:80"
```

然后访问：

```text
http://localhost:8080
```

## 技术栈

- 前端：Next.js、React、TypeScript、TailwindCSS、shadcn/ui 风格组件、axios、react-hook-form、zod、recharts
- 后端：FastAPI、SQLAlchemy、Alembic、OpenAI、pandas、openpyxl、BeautifulSoup、requests
- 数据库：PostgreSQL
- 预留缓存：Redis
- 部署：Docker Compose、Nginx
