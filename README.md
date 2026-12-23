# duyi-service

AI 导购后端。仓库是基于 UV Workspace 的 Python 单体仓库，提供 FastAPI 异步接口、PostgreSQL 存储、JWT 登录、阿里云 OSS 直传，以及按商品上下文进行的 AI 对话。

## 功能

- 用户注册、登录、查看资料、修改密码
- 分类、商品、SKU 的增删改查，以及 SKU 库存调整
- 系统设置：JWT 过期时间、阿里云 OSS、AI 服务
- 获取 OSS 上传签名，由前端直传对象存储
- 按商品保存 AI 会话，支持普通查询、SSE 流式输出和 WebSocket
- 健康检查：`/health` 检查进程，`/health/ready` 检查数据库

开发环境下可打开 `http://127.0.0.1:8080/docs` 查看接口文档。`ENVIRONMENT=production` 时关闭 `/docs`、`/redoc` 和 `/openapi.json`。

## 技术栈

| 部分 | 选型 |
|---|---|
| 语言与依赖 | Python `>=3.14`，UV Workspace |
| Web | FastAPI，Uvicorn |
| 数据 | PostgreSQL，SQLAlchemy async，asyncpg，Alembic |
| 配置 | Pydantic Settings，读取项目根目录 `.env` |
| 认证 | JWT（HS256），密码使用 bcrypt |
| 前端演示 | React 19，Vite，pnpm workspace，Node.js `>=22` |
| 部署 | Docker 多阶段构建，Helm Chart，Kubernetes |

## 目录

```text
.
├── apps/web-service/          # FastAPI 服务
│   ├── app/api/               # 路由
│   ├── app/core/              # 配置、数据库、认证、中间件、日志
│   ├── app/model/             # ORM 模型
│   ├── app/schema/            # 请求与响应模型
│   ├── app/service/           # 业务逻辑
│   ├── migrations/            # Alembic 迁移
│   └── test/                  # unit / integration / e2e
├── packages/duyi-utils/       # JWT、密码、OSS、AI 调用等公共库
├── demo/                      # login-demo、upload-demo、ai-demo
├── docker/ci/                 # CI 镜像
├── docker/cd/                 # CD 镜像（kubectl、Helm）
├── k8s/                       # Helm Chart
├── Dockerfile                 # 生产镜像
├── Makefile                   # 常用命令
├── .env.example               # 本地开发配置模板
└── .env.test.example          # 测试配置模板
```

服务内部分层为：路由 `api/` → 业务 `service/` → 模型 `model/`。

## 环境准备

需要先安装：

- Python 3.14 及以上
- [uv](https://docs.astral.sh/uv/)
- PostgreSQL
- 如需运行前端演示：Node.js 22 及以上、pnpm 10

创建开发库。`.env.example` 中的默认库名是 `duyi_db`，用户是 `admin`：

```sql
CREATE USER admin WITH PASSWORD '123123';
CREATE DATABASE duyi_db OWNER admin;
```

按本机实际情况修改账号和密码即可，并同步改 `.env`。

## 快速开始

```bash
cp .env.example .env
uv sync --all-packages
make db-upgrade
make dev
```

服务监听 `http://127.0.0.1:8080`。

`WEB_JWT_SECRET_KEY` 不能为空，否则登录签发令牌会失败。数据库连接由 `.env` 中的 `DB_*` 提供。

如需示例商品数据，在迁移完成后导入：

```bash
psql -h localhost -U admin -d duyi_db -f data.sql
```

## 配置

复制 `.env.example` 为 `.env`。`.env` 和 `.env.test` 已被 Git 忽略，不要提交。

| 变量 | 说明 |
|---|---|
| `WEB_APP_NAME` | 应用名称 |
| `WEB_CORS_ORIGINS` | 允许的跨域来源，多个值用逗号分隔 |
| `WEB_CORS_EXPOSE_HEADERS` | 暴露给浏览器的响应头 |
| `WEB_JWT_SECRET_KEY` | JWT 签名密钥 |
| `DB_HOST` / `DB_PORT` / `DB_NAME` / `DB_USER` / `DB_PASSWORD` | PostgreSQL 连接 |
| `LOG_LEVEL` | 日志级别，默认 `INFO` |
| `LOG_SLOW_QUERY_THRESHOLD` | 慢查询阈值，单位毫秒，默认 `200` |
| `ENVIRONMENT` | `development` 或 `production`，默认 `development` |

OSS 和 AI 的运行配置保存在数据库 `setting` 表中，服务启动时会写入默认项。`.env` 里的 `OSS_*`、`AI_*` 不会被正在运行的接口读取。登录后通过设置接口写入：

```bash
curl -X PUT http://127.0.0.1:8080/api/settings \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '[
    {"key": "oss_endpoint", "value": "oss-cn-hangzhou.aliyuncs.com"},
    {"key": "oss_access_key_id", "value": "<AccessKey ID>"},
    {"key": "oss_access_key_secret", "value": "<AccessKey Secret>"},
    {"key": "oss_bucket_name", "value": "<Bucket>"},
    {"key": "oss_bucket_domain", "value": ""},
    {"key": "ai_api_key", "value": "<API Key>"},
    {"key": "ai_base_url", "value": "https://api.deepseek.com"},
    {"key": "ai_model", "value": "deepseek-v4-flash"}
  ]'
```

`ai_api_key` 为空时，AI 对话会返回“AI服务配置不完整，请联系管理员”。

## 数据库迁移

先保证数据库版本与代码中的迁移头一致，再生成新迁移：

```bash
make db-upgrade
make db-migrate message="add_xxx"
make db-upgrade
```

回滚一个版本：

```bash
make db-downgrade version="-1"
```

只有模型结构变化时才需要生成并执行迁移。

## 常用命令

| 命令 | 说明 |
|---|---|
| `make dev` | 启动开发服务器，端口 `8080` |
| `make debug` | 调试模式，端口 `8000`，debugpy 监听 `5678` 并等待客户端连接 |
| `make test` | 运行工具库测试，以及 Web 服务的单元测试和集成测试，覆盖率阈值 80% |
| `make test-unit` | 单元测试 |
| `make test-integration` | 集成测试 |
| `make test-e2e` | 端到端测试 |
| `make test-smoke` | 冒烟测试 |
| `make test-changed` | 只运行与变更文件相关的测试 |
| `make db-migrate message="..."` | 生成 Alembic 迁移 |
| `make db-upgrade` | 升级到最新迁移 |
| `make db-downgrade version="-1"` | 回滚迁移 |
| `make docker-build tag=0.1.0` | 构建 `linux/amd64` 镜像 |
| `make docker-push tag=0.1.0` | 推送镜像 |
| `make push-tag tag=0.1.0` | 创建并推送 Git 标签 |

## 测试

```bash
cp .env.test.example .env.test
```

按本机 PostgreSQL 修改 `.env.test`。测试会读取该文件，并自动创建专用库：

- 集成测试：`duyi_integration_test_db`
- 端到端测试：`duyi_e2e_test_db`

端到端测试会在 `18000` 启动服务，并在 `18001` 启动模拟 AI 服务。上传和 AI 相关测试会把 `.env.test` 中的 `OSS_*`、`AI_*` 写入设置表。`WEB_JWT_SECRET_KEY` 同样不能为空。

## 接口约定

除健康检查、SSE 和 WebSocket 外，`/api/` 下的 JSON 响应会被包装为：

```json
{
  "code": "0",
  "data": {},
  "message": "success"
}
```

需要登录的接口使用：

```http
Authorization: Bearer <access_token>
```

登录成功后，令牌在 `data.access_token`。

常见业务错误码：

| 错误码 | HTTP 状态 | 含义 |
|---|---|---|
| `401001` | 401 | 认证失败 |
| `404001` | 404 | 资源不存在 |
| `422001` | 422 | 请求数据验证失败 |
| `422002` | 422 | 数据库相关校验失败 |
| `422003` | 422 | 上传校验失败 |
| `422004` | 422 | AI 业务异常 |
| `500001` | 500 | 服务器内部错误 |

### 认证

| 方法 | 路径 | 说明 |
|---|---|---|
| `POST` | `/api/auth/register` | 注册，密码至少 6 位 |
| `POST` | `/api/auth/login` | 登录，返回访问令牌 |
| `GET` | `/api/auth/me` | 当前用户，需要登录 |
| `PUT` | `/api/auth/password` | 修改密码，需要登录 |

### 商品、分类、SKU

| 方法 | 路径 | 说明 |
|---|---|---|
| `GET` / `POST` | `/api/products` | 商品列表、创建商品 |
| `GET` / `PUT` / `DELETE` | `/api/products/{product_id}` | 商品详情、更新、删除 |
| `GET` / `POST` | `/api/categories` | 分类列表、创建分类 |
| `GET` / `PUT` / `DELETE` | `/api/categories/{category_id}` | 分类详情、更新、删除 |
| `GET` / `POST` | `/api/products/{product_id}/skus` | 某商品的 SKU 列表、创建 SKU |
| `GET` / `PUT` / `DELETE` | `/api/skus/{sku_id}` | SKU 详情、更新、删除 |
| `PATCH` | `/api/skus/{sku_id}/stock` | 调整库存 |

### 设置、上传、AI

| 方法 | 路径 | 说明 |
|---|---|---|
| `GET` / `PUT` | `/api/settings` | 读取或更新系统设置，需要登录 |
| `POST` | `/api/upload/sign` | 获取 OSS 上传签名 |
| `GET` | `/api/ai/conversation/{product_id}` | 查询当前用户与该商品的会话，需要登录 |
| `DELETE` | `/api/ai/conversation/{product_id}` | 删除会话，需要登录 |
| `GET` | `/api/ai/sse/initialize/{product_id}` | SSE 初始化会话，需要登录 |
| `POST` | `/api/ai/sse/message` | SSE 发送消息，需要登录 |
| `WS` | `/{product_id}?token=<access_token>` | WebSocket 对话 |

SSE 业务失败时，HTTP 状态仍是 `200`，错误通过 `event: error` 返回。WebSocket 客户端发送：

```json
{"action": "initialize"}
```

```json
{"action": "send_message", "content": "这款商品怎么样？"}
```

服务端返回 `type` 为 `chunk`、`done` 或 `error` 的 JSON 消息。

### 健康检查

| 方法 | 路径 | 说明 |
|---|---|---|
| `GET` | `/health` | 进程存活检查 |
| `GET` | `/health/ready` | 数据库就绪检查 |

## 前端演示

先启动后端，再在仓库根目录安装并启动演示：

```bash
pnpm install
pnpm dev:login
pnpm dev:upload
pnpm dev:ai
```

| 演示 | 命令 | 说明 |
|---|---|---|
| `demo/login-demo` | `pnpm dev:login` | 注册、登录、系统设置 |
| `demo/upload-demo` | `pnpm dev:upload` | 登录后获取上传签名并直传 OSS |
| `demo/ai-demo` | `pnpm dev:ai` | 登录、商品列表、SSE / WebSocket 对话，开发端口 `3000` |

演示页会把 `/api` 代理到 `http://127.0.0.1:8080`。

## Docker

生产镜像基于 Python 3.14。构建阶段安装依赖，运行阶段复制虚拟环境和迁移脚本。容器启动时先执行 `alembic upgrade head`，再监听 `8080`。

```bash
make docker-build tag=0.1.0
make docker-push tag=0.1.0
```

当前 Makefile 构建并推送的镜像是：

```text
crpi-uufo1qbvuz3u2wb3.cn-shanghai.personal.cr.aliyuncs.com/duyiedu/duyi-service:<tag>
```

构建命令带有 `--platform linux/amd64`。如果推送到阿里云个人版容器镜像服务时出现 `unknown manifest class for application/vnd.oci.empty.v1+json`，需要关闭 BuildKit 证明信息后重新构建：

```bash
docker build --platform linux/amd64 --provenance=false --sbom=false \
  -t <镜像名>:<标签> .
```

`.dockerignore` 会排除 `.env`、`.env.test`、虚拟环境和前端依赖。

CI 镜像定义在 `docker/ci/Dockerfile`，CD 镜像定义在 `docker/cd/Dockerfile`，后者包含 kubectl 和 Helm 3.16.3。

## Kubernetes

Chart 位于 `k8s/`。部署前修改 `k8s/values.yaml`：

- `image.repository` 和 `image.tag`
- `imagePullSecrets`，集群中需要已有拉取镜像的 Secret
- `db.host`、`db.port`、`db.name`、`db.user`
- `secret.dbPassword`、`secret.jwtSecretKey`

当前 values 中的镜像是杭州 VPC 地址：

```text
crpi-qw2o2j4gahle2bi6-vpc.cn-hangzhou.personal.cr.aliyuncs.com/ff_acr/ff-service:0.1.1
```

它和 Makefile 里的上海镜像地址不是同一个仓库，发布前要改成实际推送的地址。

```bash
helm upgrade --install duyi-service ./k8s -f k8s/values.yaml
```

Chart 会创建：

- Deployment，默认 3 副本，滚动更新
- init 容器，启动前执行数据库迁移
- ClusterIP Service，端口 `8080`
- ConfigMap 与 Secret
- HPA，CPU 利用率 70% 时在 3 到 10 副本之间伸缩
- 阿里云日志采集配置

存活探针请求 `/health`，就绪探针请求 `/health/ready`。生产环境变量 `ENVIRONMENT=production`。
