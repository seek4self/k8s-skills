---
name: dockerfile-generator
description: 创建、生成或编写 Dockerfile 和多阶段 Docker 镜像。用于容器化应用程序。
---

# Dockerfile 生成器

## 概述

此技能提供了生成生产就绪 Dockerfile 的综合工作流程，内置安全、优化和最佳实践。生成多阶段构建、安全加固配置和优化的层结构，具有自动验证和迭代错误修复功能。

**主要特性：**
- 多阶段构建以获得最佳镜像大小（减少 50-85%）
- 安全加固（非 root 用户、最小基础镜像、无密钥）
- 层缓存优化以加快构建速度
- 特定于语言的模板（Node.js、Python、Go、Java）
- 自动生成 .dockerignore
- 与 `dockerfile-validator` 集成进行验证
- 迭代验证和错误修复（如果发现错误，至少迭代 1 次）
- 本地参考加文档查找回退链，用于框架特定模式

## 何时使用此技能

在以下情况下调用此技能：
- 从头开始创建新的 Dockerfile
- 容器化应用程序（Node.js、Python、Go、Java 或其他语言）
- 实现多阶段构建以进行大小优化
- 将现有 Dockerfile 转换为最佳实践
- 生成生产就绪的容器配置
- 优化 Docker 构建以获得安全性和性能
- 用户要求"创建"、"生成"、"构建"或"编写" Dockerfile
- 为微服务实现容器化
- 设置 CI/CD 管道容器构建

### 触发短语

当请求包含以下措辞时立即使用此技能：
- "为我的应用生成一个生产 Dockerfile"
- "为 <language/framework> 创建一个多阶段 Dockerfile"
- "使用安全最佳实践将此服务容器化"
- "优化此 Dockerfile 以获得大小和构建速度"
- "编写用于部署的 Dockerfile 和 .dockerignore"

## 不要将此技能用于

- 验证现有的 Dockerfile（改用 `dockerfile-validator`）
- 构建或运行容器（使用 docker build/run 命令）
- 调试运行中的容器（使用 docker logs、docker exec）
- 管理 Docker 镜像或仓库

## 确定性执行模型

按顺序运行这些阶段，除非跳过原因在最终输出中报告，否则不要跳过阶段。

1. 收集需求（语言、运行时版本、入口点、暴露端口、包管理器、健康端点）。
2. 加载参考（首先是本地参考文件；仅当本地参考不足时使用外部文档）。
3. 生成 Dockerfile 和 `.dockerignore`。
4. 使用 `dockerfile-validator` 或本地回退工具进行验证。
5. 迭代修复直到满足停止条件。
6. 发布最终产物以及验证/审计报告。

阶段 5 的停止条件：
- 当验证错误为零且没有未批准的警告时停止。
- 最多 3 次迭代，然后为未解决的发现发出有意偏差报告。

## 参考路径映射

根据需要直接通过路径查阅这些文件：
- `references/security_best_practices.md` 用于非 root 用户、密钥处理、基础镜像加固、漏洞扫描。
- `references/optimization_patterns.md` 用于多阶段策略、缓存优化、层减少、BuildKit 缓存挂载。
- `references/language_specific_guides.md` 用于语言/框架运行时和包管理器模式。
- `references/multistage_builds.md` 用于高级阶段拆分和产物复制模式。

## Dockerfile 生成工作流程

生成 Dockerfile 时遵循此工作流程。根据用户需求进行调整：

### 阶段 1：收集需求

**目标：** 了解需要容器化的内容并收集所有必要信息。

**要收集的信息：**

1. **应用程序详细信息：**
   - 编程语言和版本（Node.js 18/20、Python 3.11/3.12、Go 1.21+、Java 17/21 等）
   - 应用程序类型（Web 服务器、API、CLI 工具、批处理作业等）
   - 框架（Express、FastAPI、Spring Boot 等）
   - 入口点（主文件、要运行的命令）

2. **依赖项：**
   - 包管理器（npm/yarn/pnpm、pip/poetry、go mod、maven/gradle）
   - 系统依赖项（构建工具、库等）
   - 构建时与运行时依赖项

3. **应用程序配置：**
   - 要暴露的端口
   - 需要的环境变量
   - 配置文件
   - 健康检查端点（用于 Web 服务）
   - 卷挂载（如果有）

4. **构建需求：**
   - 构建命令
   - 测试命令（可选）
   - 编译需求（用于编译语言）
   - 静态资源生成

5. **生产需求：**
   - 预期的镜像大小限制
   - 安全需求
   - 扩展需求
   - 资源限制（CPU、内存）

**如果信息缺失或不清晰，使用 AskUserQuestion。**

**示例问题：**
```
- 您的应用程序使用什么编程语言和版本？
- 运行应用程序的主要入口点是什么？
- 您的应用程序暴露任何端口吗？如果有，是哪些？
- 除了基础语言运行时之外，您需要任何系统依赖项吗？
- 您的应用程序需要健康检查端点吗？
```

### 阶段 2：框架/库文档查找（如果需要）

**目标：** 研究框架特定的容器化模式和最佳实践。

**何时执行此阶段：**
- 用户提到特定框架（Next.js、Django、FastAPI、Spring Boot 等）
- 应用程序具有复杂的构建需求
- 需要框架特定优化的指导

**研究过程（严格的回退链）：**

1. **首先读取本地参考（必需）：**
   - `references/security_best_practices.md`
   - `references/optimization_patterns.md`
   - `references/language_specific_guides.md`

2. **当本地参考不足时使用 Context7 文档查找（首选外部来源）：**
   ```
   使用 mcp__context7__resolve-library-id 和框架名称
   然后使用 mcp__context7__query-docs 和查询：
   "docker deployment production build"
   ```

3. **仅当 Context7 不可用或缺少所需详细信息时使用 Web 搜索：**
   ```
   "<framework>" "<version>" dockerfile production deployment best practices
   ```

4. **如果外部查找不可用（离线/工具限制）：**
   - 继续使用此文件中的本地参考和语言模板。
   - 在输出中明确说明假设。
   - 在最终报告中标记查找限制。

5. **仅提取可操作的数据：**
   - 推荐的基础镜像 + 版本策略
   - 构建优化技术
   - 必需的运行时环境变量
   - 生产与开发差异
   - 框架特定的安全需求

### 阶段 3：生成 Dockerfile

**目标：** 创建遵循最佳实践的生产就绪多阶段 Dockerfile。

**核心原则：**

1. **多阶段构建（编译语言必需，推荐用于所有）：**
   - 将构建阶段与运行时阶段分开
   - 将构建工具排除在最终镜像之外
   - 仅复制必要的产物
   - 结果是镜像大小减少 50-85%

2. **安全加固（必需）：**
   - 使用特定版本标签（永远不要使用 :latest）
   - 以非 root 用户身份运行（创建专用用户）
   - 使用最小基础镜像（alpine、distroless）
   - 不要硬编码密钥
   - 扫描基础镜像中的漏洞

3. **层优化（必需）：**
   - 按从最少到最频繁更改的顺序排列指令
   - 在应用程序代码之前复制依赖文件
   - 使用 && 组合相关的 RUN 命令
   - 在同一层清理包管理器缓存
   - 有效利用构建缓存

4. **生产就绪（必需）：**
   - 为服务添加 HEALTHCHECK
   - 对 ENTRYPOINT/CMD 使用 exec 形式
   - 将 WORKDIR 设置为绝对路径
   - 使用 EXPOSE 记录暴露的端口

**特定于语言的模板：**

#### Node.js 多阶段 Dockerfile

> **构建阶段依赖规则：** 如果应用程序有构建步骤（TypeScript、
> Vite、Webpack 等），在构建器阶段安装**所有**依赖（省略
> `--only=production`），然后在构建后修剪开发依赖。在构建步骤之前使用
> `--only=production` 会导致 `npm run build` 失败
> 因为未安装开发工具。

```dockerfile
# syntax=docker/dockerfile:1

# 构建阶段 —— 安装所有依赖，以便构建工具（tsc、vite 等）可用，
# 然后修剪开发依赖，以便生产阶段仅发送运行时所需的内容。
FROM node:20-alpine AS builder
WORKDIR /app

# 复制依赖文件以进行缓存
COPY package*.json ./
# 安装所有依赖（包括构建步骤所需的 devDependencies）
RUN npm ci && \
    npm cache clean --force

# 复制应用程序代码
COPY . .

# 构建应用程序并修剪开发依赖
RUN npm run build && \
    npm prune --production

# 生产阶段
FROM node:20-alpine AS production
WORKDIR /app

# 设置生产环境
ENV NODE_ENV=production

# 创建非 root 用户
RUN addgroup -g 1001 -S nodejs && \
    adduser -S nodejs -u 1001

# 从构建器复制修剪后的 node_modules 和构建的应用程序
COPY --from=builder --chown=nodejs:nodejs /app/node_modules ./node_modules
COPY --from=builder --chown=nodejs:nodejs /app .

# 切换到非 root 用户
USER nodejs

# 暴露端口
EXPOSE 3000

# 健康检查
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD node -e "require('http').get('http://localhost:3000/health', (r) => {process.exit(r.statusCode === 200 ? 0 : 1)})"

# 启动应用程序
CMD ["node", "index.js"]
```

> **简单应用（无构建步骤）：** 如果没有编译或打包，在构建器阶段仅安装生产依赖，并从主机上下文复制源：
> ```dockerfile
> RUN npm ci --only=production && npm cache clean --force
> ...
> COPY --from=builder --chown=nodejs:nodejs /app/node_modules ./node_modules
> COPY --chown=nodejs:nodejs . .
> ```

#### Python 多阶段 Dockerfile

```dockerfile
# syntax=docker/dockerfile:1

# 构建阶段
FROM python:3.12-slim AS builder
WORKDIR /app

# 安装构建依赖
# hadolint ignore=DL3008
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# 复制依赖文件
COPY requirements.txt .

# 安装 Python 依赖
RUN pip install --no-cache-dir --user -r requirements.txt

# 生产阶段
FROM python:3.12-slim AS production
WORKDIR /app

# 创建非 root 用户
RUN useradd -m -u 1001 appuser

# 从构建器复制依赖
COPY --from=builder /root/.local /home/appuser/.local

# 复制应用程序代码
COPY --chown=appuser:appuser . .

# 更新 PATH 并设置 Python 生产环境变量
# PYTHONUNBUFFERED=1 确保 stdout/stderr 立即刷新（对容器日志至关重要）
# PYTHONDONTWRITEBYTECODE=1 防止将 .pyc 文件写入磁盘
ENV PATH=/home/appuser/.local/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# 切换到非 root 用户
USER appuser

# 暴露端口
EXPOSE 8000

# 健康检查（根据需要调整端点）
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health').read()" || exit 1

# 启动应用程序
CMD ["python", "app.py"]
```

#### Go 多阶段 Dockerfile

```dockerfile
# syntax=docker/dockerfile:1

# 构建阶段
FROM golang:1.21-alpine AS builder
WORKDIR /app

# 复制 go mod 文件
COPY go.mod go.sum ./
RUN go mod download

# 复制源代码
COPY . .

# 构建应用程序
RUN CGO_ENABLED=0 GOOS=linux go build -a -ldflags="-s -w" -o main .

# 生产阶段（使用 distroless 以获得最小镜像）
# gcr.io/distroless/static-debian12 是一个特定的标签；对于非 Docker Hub 仓库，hadolint DL3006 是
# 误报。
# hadolint ignore=DL3006
FROM gcr.io/distroless/static-debian12 AS production
WORKDIR /

# 从构建器复制二进制文件
COPY --from=builder /app/main /main

# 暴露端口
EXPOSE 8080

# HEALTHCHECK 在 distroless 镜像中不受支持（没有可用的 shell）

# 切换到非 root 用户（distroless 默认以 nonroot 身份运行）
USER nonroot:nonroot

# 启动应用程序
ENTRYPOINT ["/main"]
```

#### Java 多阶段 Dockerfile

```dockerfile
# syntax=docker/dockerfile:1

# 构建阶段
FROM eclipse-temurin:21-jdk-jammy AS builder
WORKDIR /app

# 复制 Maven wrapper 和 pom.xml
COPY mvnw pom.xml ./
COPY .mvn .mvn

# 下载依赖（缓存层）
RUN ./mvnw dependency:go-offline

# 复制源代码
COPY src ./src

# 构建应用程序
RUN ./mvnw clean package -DskipTests && \
    mv target/*.jar target/app.jar

# 生产阶段（使用 JRE 而不是 JDK）
FROM eclipse-temurin:21-jre-jammy AS production
WORKDIR /app

# 安装健康检查依赖并创建非 root 用户
# hadolint ignore=DL3008
RUN apt-get update && apt-get install -y --no-install-recommends curl && \
    rm -rf /var/lib/apt/lists/* && \
    useradd -m -u 1001 appuser

# 从构建器复制 JAR
COPY --from=builder --chown=appuser:appuser /app/target/app.jar ./app.jar

# 切换到非 root 用户
USER appuser

# 暴露端口
EXPOSE 8080

# 健康检查
HEALTHCHECK --interval=30s --timeout=3s --start-period=40s --retries=3 \
    CMD curl -f http://localhost:8080/actuator/health || exit 1

# 启动应用程序
ENTRYPOINT ["java", "-jar", "app.jar"]
```

**选择逻辑：**
- Node.js：用于 JavaScript/TypeScript 应用程序
- Python：用于 Python 应用程序（Web、API、脚本）
- Go：用于 Go 应用程序（非常适合最小镜像）
- Java：用于 Spring Boot、Quarkus 或其他 Java 框架
- Generic：为其他语言创建自定义 Dockerfile

**始终包括：**
1. 语法指令：`# syntax=docker/dockerfile:1`
2. 多阶段构建（构建 + 生产阶段）
3. 非 root 用户创建和使用
4. 服务的 HEALTHCHECK（如果适用）
5. 正确的 WORKDIR 设置
6. EXPOSE 用于记录的端口
7. 清理包管理器缓存
8. CMD/ENTRYPOINT 的 exec 形式

### 阶段 4：生成 .dockerignore

**目标：** 创建全面的 .dockerignore 以减少构建上下文并防止密钥泄漏。

**始终使用生成的 Dockerfile 创建 .dockerignore。**

**标准 .dockerignore 模板：**

```
# Git
.git
.gitignore
.gitattributes

# CI/CD
.github
.gitlab-ci.yml
.travis.yml
.circleci

# Documentation
README.md
CHANGELOG.md
CONTRIBUTING.md
LICENSE
*.md
docs/

# Docker
Dockerfile*
docker-compose*.yml
.dockerignore

# Environment
.env
.env.*
*.local

# Logs
logs/
*.log
npm-debug.log*
yarn-debug.log*
yarn-error.log*

# Dependencies (language-specific - add as needed)
node_modules/
__pycache__/
*.pyc
*.pyo
*.pyd
.Python
venv/
.venv/
target/
*.class

# IDE
.vscode/
.idea/
*.swp
*.swo
*~
.DS_Store

# Testing
coverage/
.coverage
*.cover
.pytest_cache/
.tox/
test-results/

# Build artifacts
dist/
build/
*.egg-info/
```

**根据语言自定义：**
- Node.js：添加 `node_modules/`、`npm-debug.log`、`yarn-error.log`
- Python：添加 `__pycache__/`、`*.pyc`、`.venv/`、`.pytest_cache/`
- Go：添加 `vendor/`、`*.exe`、`*.test`
- Java：添加 `target/`、`*.class`、`*.jar`（最终产物除外）

### 阶段 5：使用 `dockerfile-validator` 进行验证

**目标：** 确保生成的 Dockerfile 遵循最佳实践且没有未解决的关键发现。

**必需：生成后始终运行验证。**

**主路径（首选）：**
1. 调用 `dockerfile-validator`。
2. 按严重程度捕获发现（`error`、`warning`、`info`）。
3. 首先优先处理安全和可重复性发现。

**回退路径（如果技能调用不可用）：**
1. 尝试直接使用本地验证器脚本：
   ```bash
   bash ../dockerfile-validator/scripts/dockerfile-validate.sh Dockerfile
   ```
2. 如果该路径不可用，直接运行可用工具：
   ```bash
   hadolint Dockerfile
   checkov -f Dockerfile --framework dockerfile
   ```
3. 如果一个或多个工具不可用，继续生成并在最终报告中报告每个跳过的检查。

**预期的验证器阶段：**
```
[1/4] 语法验证 (hadolint)
[2/4] 安全扫描 (Checkov)
[3/4] 最佳实践验证
[4/4] 优化分析
```

### 阶段 6：验证-迭代循环（显式需求）

**目标：** 应用具有可审计迭代记录的确定性修复循环。

**循环规则（必需）：**
1. 至少运行一次验证。
2. 如果存在任何 `error`，应用修复并重新运行验证。
3. 继续直到：
   - 没有 `error` 剩余，或
   - 迭代计数达到 3。
4. 对于 `warning`，要么修复它，要么将其标记为带有理由的有意偏差。
5. 永远不要静默抑制发现。

**迭代日志格式（必需）：**

| 迭代 | 使用的命令/路径 | 错误 | 警告 | 应用的修复 | 结果 |
|-----------|-------------------|--------|----------|---------------|--------|
| 1 | `dockerfile-validator` 或回退命令 | N | N | 简短摘要 | 通过/失败 |
| 2 | ... | N | N | 简短摘要 | 通过/失败 |
| 3 | ... | N | N | 简短摘要 | 通过/失败 |

**常见修复：**
- 为基础镜像添加版本标签
- 在 CMD/ENTRYPOINT 之前添加 USER 指令
- 为服务添加 HEALTHCHECK
- 在安全的范围内组合 RUN 命令
- 在同一层清理包缓存
- 在不需要存档/url 行为的地方用 `COPY` 替换 `ADD`

### 阶段 7：最终审查和审计报告

**目标：** 交付可运行的产物以及可审计的报告。

**可交付成果（必需）：**
1. 生成的文件：
   - Dockerfile（已验证和优化）
   - `.dockerignore`（全面）
2. 验证摘要：
   - 使用的工具路径（主路径 vs 回退）
   - 按严重程度的发现
   - 循环后的最终状态
3. 阶段 6 的迭代日志表。
4. 有意偏差报告（仅在适用时）。
5. 使用说明。
6. 优化指标和后续步骤。

**有意偏差报告（当任何发现未修复时必需）：**

| ID | 规则/检查 | 严重程度 | 决策 | 理由 | 风险 | 缓解 | 到期/审查日期 |
|----|------------|----------|----------|---------------|------|------------|--------------------|
| DEV-001 | 例如，DL3059 | 警告 | 已接受 | 构建步骤可读性需求 | 轻微的层开销 | 重构后重新访问 | YYYY-MM-DD |

**使用说明模板：**
```bash
# 构建镜像
docker build -t myapp:1.0 .

# 运行容器
docker run -p 3000:3000 myapp:1.0

# 探测健康端点（如果暴露）
curl http://localhost:3000/health
```

**优化指标（必需）：**
```
## 优化指标

| 指标 | 估计 |
|--------|----------|
| 镜像大小 | ~150MB（无多阶段 ~500MB，减少 70%） |
| 构建缓存 | 为依赖项启用层缓存 |
| 安全 | 非 root 用户、最小基础镜像、无密钥 |
```

**特定于语言的大小估计：**
- **Node.js**：使用 Alpine ~50-150MB（使用完整 node 镜像 ~1GB）
- **Python**：使用 slim ~150-250MB（使用完整 python 镜像 ~900MB）
- **Go**：使用 distroless/scratch ~5-20MB（使用完整 golang 镜像 ~800MB）
- **Java**：使用 JRE ~200-350MB（使用 JDK ~500MB+）

**后续步骤（必需）：**
```
## 后续步骤

- [ ] 本地测试构建：`docker build -t myapp:1.0 .`
- [ ] 运行并验证容器是否按预期工作
- [ ] 更新 CI/CD 管道以使用新的 Dockerfile
- [ ] 考虑 BuildKit 缓存挂载以加快构建（参见 references/optimization_patterns.md）
- [ ] 使用 `docker scout` 或 `trivy` 设置自动漏洞扫描
- [ ] 推送到仓库并部署
```

## 生成脚本（可选参考）

`scripts/` 目录包含用于在此技能之外手动生成 Dockerfile 的独立 bash 脚本：

- `generate_nodejs.sh` - 用于 Node.js Dockerfile 的 CLI 工具
- `generate_python.sh` - 用于 Python Dockerfile 的 CLI 工具
- `generate_golang.sh` - 用于 Go Dockerfile 的 CLI 工具
- `generate_java.sh` - 用于 Java Dockerfile 的 CLI 工具
- `generate_dockerignore.sh` - 用于 .dockerignore 生成的 CLI 工具

**目的：** 这些脚本是参考实现和手动工具，适用于希望通过命令行生成 Dockerfile 而不使用技能调用的用户。它们演示了嵌入此技能中的相同最佳实践。

**使用此技能时：** Codex 直接使用本文档中记录的模板和模式生成 Dockerfile，而不是调用这些脚本。本文档中的模板是权威来源。

**脚本使用示例：**
```bash
# 手动 Dockerfile 生成
cd devops-skills-plugin/skills/dockerfile-generator/scripts
./generate_nodejs.sh --version 20 --port 3000 --output Dockerfile
```

**Node/Python 入口点标志（脚本模式）：**

| 标志 | 目的 | 说明 |
|------|---------|-------|
| `--entry` | 传统简写入口点 | 仅简单的空格分割。带引号的值被拒绝。 |
| `--entry-cmd` | 首选命令/可执行文件 | 与重复的 `--entry-arg` 一起使用以获得精确的 argv 控制。 |
| `--entry-arg` | 首选参数值 | 为每个参数重复；每个参数的空格被保留。 |

```bash
# 推荐用于包含空格的参数
./generate_nodejs.sh \
  --entry-cmd node \
  --entry-arg server.js \
  --entry-arg --message \
  --entry-arg "hello world"
```

## 最佳实践参考

### 安全最佳实践

1. **使用特定标签：**
   ```dockerfile
   # 不好
   FROM node:alpine

   # 好
   FROM node:20-alpine

   # 更好（使用摘要以获得可重复性）
   FROM node:20-alpine@sha256:abc123...
   ```

2. **以非 root 身份运行：**
   ```dockerfile
   # 创建用户
   RUN addgroup -g 1001 -S appgroup && \
       adduser -S appuser -u 1001 -G appgroup

   # 在 CMD 之前切换到用户
   USER appuser
   ```

3. **使用最小基础镜像：**
   - Alpine Linux（小、安全）
   - Distroless（没有 shell，最小攻击面）
   - 特定运行时镜像（node:alpine vs node:latest）

4. **永远不要硬编码密钥：**
   ```dockerfile
   # 不好
   ENV API_KEY=secret123

   # 好 - 使用构建密钥
   # docker build --secret id=api_key,src=.env
   RUN --mount=type=secret,id=api_key \
       API_KEY=$(cat /run/secrets/api_key) ./configure
   ```

### 优化最佳实践

1. **层缓存：**
   ```dockerfile
   # 首先复制依赖文件
   COPY package.json package-lock.json ./
   RUN npm ci

   # 最后复制应用程序代码
   COPY . .
   ```

2. **组合 RUN 命令：**
   ```dockerfile
   # 不好（创建 3 层）
   RUN apt-get update
   RUN apt-get install -y curl
   RUN rm -rf /var/lib/apt/lists/*

   # 好（创建 1 层）
   RUN apt-get update && \
       apt-get install -y --no-install-recommends curl && \
       rm -rf /var/lib/apt/lists/*
   ```

3. **多阶段构建：**
   ```dockerfile
   # 构建阶段 - 可以很大
   FROM node:20 AS builder
   WORKDIR /app
   COPY . .
   RUN npm install && npm run build

   # 生产阶段 - 最小
   FROM node:20-alpine
   COPY --from=builder /app/dist ./dist
   CMD ["node", "dist/index.js"]
   ```

### 生产就绪

1. **健康检查：**
   ```dockerfile
   HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
       CMD curl -f http://localhost:3000/health || exit 1
   ```

2. **正确的信号：**
   ```dockerfile
   # 对正确的信号处理使用 exec 形式
   CMD ["node", "server.js"]  # 好
   CMD node server.js         # 不好（没有信号转发）
   ```

3. **元数据：**
   ```dockerfile
   LABEL maintainer="team@example.com" \
         version="1.0.0" \
         description="My application"
   ```

## 常见模式

### 模式 1：使用 Next.js 的 Node.js

```dockerfile
# syntax=docker/dockerfile:1
FROM node:20-alpine AS deps
WORKDIR /app
COPY package*.json ./
RUN npm ci

FROM node:20-alpine AS builder
WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY . .
RUN npm run build

FROM node:20-alpine AS runner
WORKDIR /app
ENV NODE_ENV=production
RUN addgroup -g 1001 -S nodejs && \
    adduser -S nextjs -u 1001
COPY --from=builder --chown=nextjs:nodejs /app/.next ./.next
COPY --from=builder --chown=nextjs:nodejs /app/public ./public
COPY --from=builder /app/node_modules ./node_modules
COPY --from=builder /app/package.json ./package.json
USER nextjs
EXPOSE 3000
CMD ["npm", "start"]
```

### 模式 2：使用 FastAPI 的 Python

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-slim AS builder
WORKDIR /app
# hadolint ignore=DL3008
RUN apt-get update && apt-get install -y --no-install-recommends gcc && \
    rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

FROM python:3.12-slim
WORKDIR /app
RUN useradd -m -u 1001 appuser
COPY --from=builder /root/.local /home/appuser/.local
COPY --chown=appuser:appuser . .
ENV PATH=/home/appuser/.local/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1
USER appuser
EXPOSE 8000
HEALTHCHECK CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')" || exit 1
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### 模式 3：Go CLI 工具

```dockerfile
# syntax=docker/dockerfile:1
FROM golang:1.21-alpine AS builder
WORKDIR /app
COPY go.* ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -ldflags="-s -w" -o /bin/app

FROM scratch
COPY --from=builder /bin/app /app
ENTRYPOINT ["/app"]
```

## 现代 Docker 特性 (2025)

### 使用 BuildX 进行多平台构建

**用例：** 构建在 AMD64 和 ARM64 架构（例如 x86 服务器和 Apple Silicon Mac）上都适用的镜像。

**启用 BuildX：**
```bash
# BuildX 默认包含在 Docker Desktop 中
# 对于 Linux，确保 BuildX 已安装
docker buildx version
```

**创建多平台镜像：**
```bash
# 为多平台构建
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t myapp:latest \
  --push \
  .

# 为当前平台构建并加载（测试）
docker buildx build \
  --platform linux/amd64 \
  -t myapp:latest \
  --load \
  .
```

**Dockerfile 注意事项：**
```dockerfile
# 大多数 Dockerfile 自动跨平台工作
# 在需要时使用特定于平台的基础镜像
FROM --platform=$BUILDPLATFORM node:20-alpine AS builder

# 访问构建参数以获取平台信息
ARG TARGETPLATFORM
ARG BUILDPLATFORM
RUN echo "Building on $BUILDPLATFORM for $TARGETPLATFORM"
```

**何时使用：**
- 部署到混合基础设施（x86 + ARM）
- 在开发中支持 Apple Silicon Mac
- 为 AWS Graviton（基于 ARM）实例优化
- 构建跨平台 CLI 工具

### 软件物料清单 (SBOM)

**用例：** 为供应链安全和合规性生成 SBOM（在 2025 年越来越需要）。

**在构建期间生成 SBOM：**
```bash
# 使用 BuildKit 生成 SBOM（Docker 24.0+）
docker buildx build \
  --sbom=true \
  -t myapp:latest \
  .

# SBOM 作为证明附加到镜像
# 查看 SBOM
docker buildx imagetools inspect myapp:latest --format "{{ json .SBOM }}"
```

**从现有镜像生成 SBOM：**
```bash
# 使用 Syft
syft myapp:latest -o json > sbom.json

# 使用 Docker Scout
docker scout sbom myapp:latest
```

**SBOM 好处：**
- 跨供应链的漏洞跟踪
- 许可证合规性验证
- 依赖透明度
- 安全审查的审计跟踪
- 政府/企业合同所需

**与 CI/CD 集成：**
```yaml
# GitHub Actions 示例
- name: Build with SBOM
  run: |
    docker buildx build \
      --sbom=true \
      --provenance=true \
      -t myapp:latest \
      --push \
      .
```

### BuildKit 缓存挂载（高级）

**用例：** 通过跨构建持久化包管理器缓存，显著加快构建速度。

**已在 `references/optimization_patterns.md` 中详细涵盖。**

**快速参考：**
```dockerfile
# syntax=docker/dockerfile:1

# NPM 缓存挂载（构建速度提高 30-50%）
RUN --mount=type=cache,target=/root/.npm \
    npm ci

# Go 模块缓存
RUN --mount=type=cache,target=/go/pkg/mod \
    go mod download

# Pip 缓存
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install -r requirements.txt
```

## 错误处理

### 常见生成问题

1. **缺少依赖文件：**
   - 确保 package.json、requirements.txt、go.mod、pom.xml 存在
   - 要求用户提供或生成模板

2. **未知框架：**
   - 首先使用本地参考，然后 Context7，然后 Web 搜索
   - 回退到通用模板
   - 询问用户特定的运行时/构建需求

3. **验证失败：**
   - 自动应用修复
   - 迭代直到干净
   - 记录任何抑制

## 与其他技能集成

此技能与以下技能很好地结合使用：
- **dockerfile-validator** - 验证生成的 Dockerfile（必需）
- **k8s-yaml-generator** - 为容器生成 Kubernetes 部署
- **helm-generator** - 使用容器镜像创建 Helm charts

## 注意事项

- **始终使用多阶段构建**用于编译语言
- **始终创建非 root 用户**为了安全
- **始终生成 .dockerignore**以防止密钥泄漏
- **始终验证**使用 `dockerfile-validator`（或显式回退检查）
- **如果验证发现错误，至少迭代一次**
- 尽可能使用 alpine 或 distroless 基础镜像
- 固定所有版本标签（永远不要使用 :latest）
- 在同一层清理包管理器缓存
- 按从最少到最频繁更改的顺序排列 Dockerfile 指令
- 使用 BuildKit 特性进行高级优化
- 在提交之前在本地测试构建
- 保持 Dockerfile 简单且可维护
- 用注释记录任何不明显的模式

## 完成标准

仅当以下所有项都为真时，才将任务标记为完成：
- 已生成 Dockerfile 和 `.dockerignore`。
- 已通过 `dockerfile-validator` 或记录的回退命令执行验证。
- 存在验证-迭代循环证据（带有命令路径、计数和修复的迭代日志）。
- 没有剩余的验证 `error` 发现。
- 每个剩余的 `warning` 都有修复或有意偏差报告行。
- 输出包括优化指标和可操作的后续步骤。

## 来源

此技能基于对权威来源的全面研究：

**官方 Docker 文档：**
- [Docker 最佳实践](https://docs.docker.com/build/building/best-practices/)
- [多阶段构建](https://docs.docker.com/get-started/docker-concepts/building-images/multi-stage-builds/)
- [Dockerfile 参考](https://docs.docker.com/reference/dockerfile/)

**安全指南：**
- [Dockerfile 最佳实践 2025](https://blog.bytescrum.com/dockerfile-best-practices-2025-secure-fast-and-modern)
- [Docker 安全最佳实践](https://betterstack.com/community/guides/scaling-docker/docker-build-best-practices/)

**优化资源：**
- [Docker 多阶段构建指南](https://spacelift.io/blog/docker-multistage-builds)
- [构建优化的 Docker 镜像](https://developers-heaven.net/blog/building-optimized-docker-images-dockerfile-best-practices-multi-stage-builds/)
