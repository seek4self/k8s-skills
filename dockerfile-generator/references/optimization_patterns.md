# Dockerfile 优化模式

## 概述

本指南提供全面的优化技术，用于减小 Docker 镜像大小、缩短构建时间和提高运行时性能。

## 镜像大小优化

### 使用多阶段构建

**影响：** 50-85% 的大小缩减

```dockerfile
# 之前：单阶段 (500MB)
FROM node:20
WORKDIR /app
COPY . .
RUN npm install
RUN npm run build
CMD ["node", "dist/server.js"]

# 之后：多阶段 (150MB)
FROM node:20 AS builder
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM node:20-alpine
WORKDIR /app
COPY --from=builder /app/dist ./dist
COPY --from=builder /app/node_modules ./node_modules
CMD ["node", "dist/server.js"]
```

### 选择最小基础镜像

**大小对比：**
```
ubuntu:22.04          → 77MB
node:20               → 996MB
node:20-slim          → 239MB
node:20-alpine        → 132MB
alpine:3.21           → 7.8MB
distroless/static     → 2MB
scratch               → 0MB
```

**选择指南：**
- **完整 OS (ubuntu, debian)：** 当您需要许多系统工具时
- **Slim 变体：** 大小和兼容性的良好平衡
- **Alpine：** 最小尺寸，可能有 glibc 兼容性问题
- **Distroless：** 最高安全性，最小攻击面
- **Scratch：** 仅用于静态二进制文件 (Go, Rust)

### 删除不必要的文件

```dockerfile
# 在同一 RUN 层中清理
RUN apt-get update && \
    apt-get install -y --no-install-recommends curl && \
    rm -rf /var/lib/apt/lists/*

# 删除构建产物
RUN npm run build && \
    rm -rf src/ tests/ docs/

# 使用 .dockerignore
# (防止文件被发送到构建上下文)
```

## 构建时间优化

### 层缓存策略

**将指令按更改频率从低到高排序：**

```dockerfile
# 不好 - 任何代码更改都会使缓存失效
COPY . /app
RUN npm install

# 好 - 单独缓存依赖
COPY package*.json /app/
RUN npm install
COPY . /app
```

**最优层顺序：**
1. 基础镜像 (FROM)
2. 系统包 (RUN apt-get)
3. 应用依赖 (package.json, requirements.txt)
4. 应用代码 (COPY . .)
5. 构建命令 (RUN build)
6. 运行时配置 (CMD, ENTRYPOINT)

### BuildKit 缓存挂载

**挂载外部缓存以在构建间持久化：**

```dockerfile
# syntax=docker/dockerfile:1

# NPM 缓存挂载
FROM node:20-alpine
WORKDIR /app
COPY package*.json ./
RUN --mount=type=cache,target=/root/.npm \
    npm ci

# Go 模块缓存
FROM golang:1.21-alpine
WORKDIR /app
COPY go.mod go.sum ./
RUN --mount=type=cache,target=/go/pkg/mod \
    go mod download

# Pip 缓存
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install -r requirements.txt
```

**启用 BuildKit：**
```bash
export DOCKER_BUILDKIT=1
docker build .
```

### 并行阶段执行

```dockerfile
# syntax=docker/dockerfile:1

FROM alpine AS fetch-1
RUN wget https://example.com/file1

FROM alpine AS fetch-2
RUN wget https://example.com/file2

FROM alpine AS final
COPY --from=fetch-1 /file1 .
COPY --from=fetch-2 /file2 .
```

BuildKit 自动并行化独立阶段。

## 层优化

### 合并 RUN 命令

```dockerfile
# 不好 - 创建 5 层
RUN apt-get update
RUN apt-get install -y curl
RUN apt-get install -y git
RUN apt-get install -y vim
RUN rm -rf /var/lib/apt/lists/*

# 好 - 创建 1 层
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        curl \
        git \
        vim && \
    rm -rf /var/lib/apt/lists/*
```

### 最小化层数

**每个指令创建一个层：**
- FROM, RUN, COPY, ADD 创建层
- ENV, WORKDIR, EXPOSE, USER 不创建显著层
- 合并相关操作

```dockerfile
# 不好 - 太多层
COPY package.json .
COPY package-lock.json .
COPY tsconfig.json .
COPY src/ ./src/
COPY tests/ ./tests/

# 好 - 更少层 (使用 .dockerignore)
COPY . .
```

### 层大小分析

```bash
# 检查层大小
docker history myimage:latest

# 查找大层
docker history --no-trunc --format "table {{.Size}}\t{{.CreatedBy}}" myimage:latest | sort -hr | head -10
```

## 依赖优化

### 仅安装生产依赖

**Node.js：**
```dockerfile
# 排除开发依赖
RUN npm ci --only=production

# 或使用 package.json 脚本
RUN npm ci --omit=dev
```

**Python：**
```dockerfile
# 创建单独的 requirements 文件
# requirements.txt (生产)
# requirements-dev.txt (开发)
RUN pip install --no-cache-dir -r requirements.txt
```

**Java (Maven)：**
```dockerfile
# 构建期间跳过测试
RUN ./mvnw clean package -DskipTests
```

### 删除开发工具

```dockerfile
# 多阶段：在构建阶段保留构建工具
FROM golang:1.21 AS builder
RUN apk add --no-cache git make
RUN make build

FROM alpine:3.21
# 最终镜像中没有构建工具
COPY --from=builder /app/binary /app/
```

## .dockerignore 优化

**减少构建上下文大小和构建时间：**

```dockerignore
# 版本控制
.git
.gitignore

# 依赖 (构建期间安装)
node_modules
vendor
__pycache__

# IDE 文件
.vscode
.idea
*.swp

# 构建产物
dist
build
target

# 文档
*.md
docs/

# CI/CD
.github
.gitlab-ci.yml

# 环境文件
.env
.env.*

# 日志
*.log
logs/

# 测试
tests/
*.test
coverage/
```

**影响：**
- 更小的构建上下文 → 更快上传到 Docker 守护进程
- 更少文件 → 更快 COPY 操作
- 不会意外泄露密钥

## 运行时性能

### 为 CMD/ENTRYPOINT 使用 Exec 形式

```dockerfile
# 不好 - Shell 形式（生成额外的 sh 进程）
CMD node server.js

# 好 - Exec 形式（直接进程执行）
CMD ["node", "server.js"]

# 好处：
# - 正确的信号处理 (SIGTERM, SIGINT)
# - 更快的启动
# - 更低的内存使用
```

### 优化应用程序

```dockerfile
# Node.js: 使用生产模式
ENV NODE_ENV=production

# Python: 使用优化字节码
ENV PYTHONOPTIMIZE=1

# Java: 设置堆大小
ENV JAVA_OPTS="-Xms512m -Xmx2048m"

# Go: 使用优化构建
RUN go build -ldflags="-s -w" -o app
```

### 健康检查

```dockerfile
# 高效的健康检查
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD wget --no-verbose --tries=1 --spider http://localhost:8080/health || exit 1

# 避免繁重的健康检查
# 不好: HEALTHCHECK CMD curl http://localhost/full-db-check
```

## 构建优化检查清单

- [ ] 使用多阶段构建
- [ ] 选择最小基础镜像 (Alpine, distroless)
- [ ] 按更改频率从低到高排列层
- [ ] 在逻辑上合并 RUN 命令
- [ ] 使用 BuildKit 缓存挂载
- [ ] 创建全面的 .dockerignore
- [ ] 仅安装生产依赖
- [ ] 在同一层清理包管理器缓存
- [ ] 从最终镜像删除开发工具
- [ ] 为 CMD/ENTRYPOINT 使用 exec 形式
- [ ] 优化生产环境应用程序
- [ ] 添加高效的健康检查

## 高级技术

### 压缩层（谨慎使用）

```bash
# 将所有层压缩为一层（失去层缓存）
docker build --squash -t myapp:latest .
```

**用例：**
- 最终生产镜像
- 当层缓存不重要时
- 在层中隐藏敏感信息（更好：使用多阶段）

**缺点：**
- 失去层缓存优势
- 初始下载更大
- 镜像历史不那么透明

### BuildKit 密钥（零拷贝密钥）

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine
RUN --mount=type=secret,id=aws_credentials \
    aws configure set credentials $(cat /run/secrets/aws_credentials)
```

```bash
docker build --secret id=aws_credentials,src=$HOME/.aws/credentials .
```

### 跨平台构建

```dockerfile
# 为多平台构建
docker buildx build \
    --platform linux/amd64,linux/arm64 \
    -t myapp:latest \
    .
```

## 测量优化影响

### 前后对比

```bash
# 构建原始版本
docker build -t myapp:before .
docker images myapp:before

# 构建优化版本
docker build -t myapp:after .
docker images myapp:after

# 比较大小
docker images --format "table {{.Repository}}\t{{.Tag}}\t{{.Size}}" | grep myapp
```

### 构建时间测量

```bash
# 测量构建时间
time docker build -t myapp:latest .

# 测量带缓存的构建
docker build -t myapp:cached .

# 测量不带缓存的构建
docker build --no-cache -t myapp:no-cache .
```

### Dive 工具（层分析）

```bash
# 安装 dive
brew install dive  # macOS
# 或从 https://github.com/wagoodman/dive 下载

# 分析镜像
dive myapp:latest
```

## 真实示例

### Node.js 优化

**之前 (996MB)：**
```dockerfile
FROM node:20
WORKDIR /app
COPY . .
RUN npm install
CMD ["node", "server.js"]
```

**之后 (50MB, 减少 95%)：**
```dockerfile
FROM node:20-alpine AS builder
WORKDIR /app
COPY package*.json ./
RUN npm ci --only=production
COPY . .

FROM node:20-alpine
WORKDIR /app
COPY --from=builder /app/node_modules ./node_modules
COPY --from=builder /app/server.js ./
CMD ["node", "server.js"]
```

### Go 优化

**之前 (800MB)：**
```dockerfile
FROM golang:1.21
WORKDIR /app
COPY . .
RUN go build -o app
CMD ["./app"]
```

**之后 (8MB, 减少 99%)：**
```dockerfile
FROM golang:1.21-alpine AS builder
WORKDIR /app
COPY go.* ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -ldflags="-s -w" -o app

FROM scratch
COPY --from=builder /app/app /app
ENTRYPOINT ["/app"]
```

## 参考

- [Docker 构建最佳实践](https://docs.docker.com/build/building/best-practices/)
- [BuildKit 文档](https://docs.docker.com/build/buildkit/)
- [多阶段构建](https://docs.docker.com/build/building/multi-stage/)
- [Docker 镜像大小优化](https://betterstack.com/community/guides/scaling-docker/docker-build-best-practices/)
