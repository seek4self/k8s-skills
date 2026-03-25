# Dockerfile 优化指南

全面优化 Docker 镜像大小、构建时间和运行时性能的指南。

## 镜像大小优化

### 1. 选择最小基础镜像

**大小对比：**
```
ubuntu:22.04          ~80 MB
alpine:3.21           ~5 MB
distroless/base       ~20 MB
scratch               ~0 MB (空)
```

**何时使用：**

**Alpine** - 通用最小 Linux
```dockerfile
FROM alpine:3.21
RUN apk add --no-cache python3
```
- ✅ 非常小 (5 MB)
- ✅ 有包管理器
- ✅ 适合解释型语言
- ⚠️ 使用 musl libc（某些 C 库存在兼容性问题）

**Distroless** - 生产容器
```dockerfile
FROM gcr.io/distroless/python3
COPY --from=builder /app /app
```
- ✅ 无 shell、包管理器（安全）
- ✅ 最小攻击面
- ✅ 小尺寸
- ⚠️ 无法进入容器调试
- ⚠️ 必须使用多阶段构建

**Scratch** - 仅静态二进制文件
```dockerfile
FROM scratch
COPY --from=builder /app/binary /
```
- ✅ 绝对最小
- ✅ 适合 Go、Rust 静态二进制文件
- ⚠️ 无 OS 工具
- ⚠️ 无调试能力

### 2. 多阶段构建

**问题：构建工具使生产镜像臃肿**

**单阶段（臃肿）：**
```dockerfile
FROM golang:1.21
WORKDIR /app
COPY . .
RUN go build -o server
CMD ["./server"]

# 结果：~1 GB（包含 Go 工具链）
```

**多阶段（优化）：**
```dockerfile
# 构建阶段
FROM golang:1.21 AS builder
WORKDIR /app
COPY . .
RUN go build -o server

# 生产阶段
FROM alpine:3.21
COPY --from=builder /app/server /server
CMD ["/server"]

# 结果：~10 MB（小 100 倍！）
```

### 3. 层优化

**合并 RUN 命令：**

```dockerfile
# 不好 - 4 层，缓存差
RUN apt-get update
RUN apt-get install -y curl
RUN curl -O https://example.com/file
RUN rm -f file

# 好 - 1 层，清理缓存
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && curl -O https://example.com/file \
    && rm -rf /var/lib/apt/lists/*
```

### 4. 包管理器缓存清理

**APT (Debian/Ubuntu)：**
```dockerfile
RUN apt-get update && apt-get install -y --no-install-recommends \
    package1 \
    package2 \
    && rm -rf /var/lib/apt/lists/*
```
- 每层节省 ~100-200 MB
- 必须在同一 RUN 命令中

**APK (Alpine)：**
```dockerfile
RUN apk add --no-cache package1 package2
```
- 根本不创建缓存
- 或：`apk add package && rm -rf /var/cache/apk/*`

**YUM/DNF (RHEL/Fedora)：**
```dockerfile
RUN yum install -y package \
    && yum clean all \
    && rm -rf /var/cache/yum
```

**Pip (Python)：**
```dockerfile
RUN pip install --no-cache-dir package
```

**NPM (Node.js)：**
```dockerfile
RUN npm ci --only=production
# 或使用缓存挂载：
RUN --mount=type=cache,target=/root/.npm \
    npm ci --only=production
```

### 5. 使用 .dockerignore

**问题：整个项目复制到镜像中**

```
.dockerignore 内容：
.git/
node_modules/
*.log
.env
tests/
docs/
README.md
```

**影响：**
- 更快的构建（更小的上下文）
- 更小的镜像（更少的文件）
- 防止意外密钥泄露

## 构建时间优化

### 1. 利用构建缓存

**顺序很重要 - 从最少到最频繁更改：**

```dockerfile
# 1. 基础镜像（很少更改）
FROM node:21-alpine

# 2. 系统依赖（很少更改）
RUN apk add --no-cache curl

# 3. 应用依赖（偶尔更改）
COPY package*.json ./
RUN npm ci

# 4. 应用代码（频繁更改）
COPY . .
RUN npm run build
```

**为什么这样有效：**
- Docker 缓存每一层
- 文件更改时层重新构建
- 将频繁更改的文件放在最后保留早期层的缓存

### 2. BuildKit 缓存挂载

**启用 BuildKit：**
```bash
export DOCKER_BUILDKIT=1
```

**使用缓存挂载：**
```dockerfile
# syntax=docker/dockerfile:1

# Python 带 pip 缓存
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install -r requirements.txt

# Node.js 带 npm 缓存
RUN --mount=type=cache,target=/root/.npm \
    npm ci

# Go 带模块缓存
RUN --mount=type=cache,target=/go/pkg/mod \
    go build -o app
```

**好处：**
- 构建间持久缓存
- 显著加快依赖安装
- 项目间共享缓存

### 3. 并行多阶段构建

```dockerfile
# 这些阶段并行运行
FROM alpine AS fetch-1
RUN wget https://example.com/file1

FROM alpine AS fetch-2
RUN wget https://example.com/file2

# 这个阶段等待两者完成
FROM alpine
COPY --from=fetch-1 /file1 .
COPY --from=fetch-2 /file2 .
```

## 运行时性能优化

### 1. 为 CMD/ENTRYPOINT 使用 Exec 形式

```dockerfile
# 不好 - shell 形式（额外的 shell 进程）
CMD python app.py

# 好 - exec 形式（直接执行）
CMD ["python", "app.py"]
```

**好处：**
- 更快启动（无 shell）
- 正确处理信号（SIGTERM）
- 更低的内存使用

### 2. 健康检查

```dockerfile
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s \
    CMD curl -f http://localhost:8080/health || exit 1
```

**好处：**
- 容器编排器可以检测不健康容器
- 自动重启
- 更好的正常运行时间

### 3. 资源感知

```dockerfile
# 使用所有可用 CPU
ENV GOMAXPROCS=0

# 或限制到特定数量
ENV GOMAXPROCS=4
```

## 语言特定优化

### Node.js

```dockerfile
FROM node:21-alpine AS builder
WORKDIR /app
COPY package*.json ./
RUN npm ci --only=production

FROM node:21-alpine
COPY --from=builder /app/node_modules ./node_modules
COPY . .
USER node
CMD ["node", "server.js"]
```

**提示：**
- 使用 `npm ci` 代替 `npm install`
- 仅安装生产依赖
- 使用 Alpine 变体（node:21-alpine vs node:21 = 150MB vs 900MB）

### Python

```dockerfile
FROM python:3.12-slim AS builder
WORKDIR /app
COPY requirements.txt .
RUN pip install --user --no-cache-dir -r requirements.txt

FROM python:3.12-slim
COPY --from=builder /root/.local /root/.local
ENV PATH=/root/.local/bin:$PATH
COPY . .
USER nobody
CMD ["python", "app.py"]
```

**提示：**
- 使用 slim 变体（python:3.12-slim vs python:3.12 = 50MB vs 1GB）
- 安装到 --user 以复制到最终阶段
- 使用 --no-cache-dir 避免 pip 缓存

### Go

```dockerfile
FROM golang:1.21-alpine AS builder
WORKDIR /src
COPY go.* ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -ldflags="-s -w" -o /app

FROM scratch
COPY --from=builder /app /app
ENTRYPOINT ["/app"]
```

**提示：**
- 对静态二进制文件使用 scratch
- 禁用 CGO 进行静态链接
- 使用 `-ldflags="-s -w"` 剥离调试信息（更小的二进制文件）

### Java

```dockerfile
FROM eclipse-temurin:21-jdk AS builder
WORKDIR /app
COPY pom.xml .
RUN mvn dependency:go-offline
COPY src ./src
RUN mvn package

FROM eclipse-temurin:21-jre-alpine
COPY --from=builder /app/target/*.jar /app.jar
CMD ["java", "-jar", "/app.jar"]
```

**提示：**
- 运行时使用 JRE 而非 JDK（更小）
- 单独下载依赖以缓存
- 考虑使用 jlink 的自定义 JRE 以获得最小镜像

## 高级技术

### 1. 多架构构建

```bash
docker buildx build --platform linux/amd64,linux/arm64 -t myapp .
```

### 2. 构建密钥

```dockerfile
# syntax=docker/dockerfile:1
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc \
    npm ci
```

```bash
docker build --secret id=npmrc,src=$HOME/.npmrc .
```

**好处：**
- 密钥不在最终镜像中
- 不在构建历史中
- 安全使用凭证

### 3. SSH 挂载

```dockerfile
RUN --mount=type=ssh \
    git clone git@github.com:private/repo.git
```

```bash
docker build --ssh default .
```

### 4. 层压缩

```bash
docker build --squash -t myapp .
```

**好处：**
- 最终镜像单层
- 如果清理命令是分开的，尺寸更小

**缺点：**
- 失去层缓存好处
- 重建更慢

## 优化检查清单

- [ ] 使用最小基础镜像（Alpine、distroless、scratch）
- [ ] 实施多阶段构建
- [ ] 合并 RUN 命令
- [ ] 清理包管理器缓存
- [ ] 按更改频率排序层
- [ ] 使用 BuildKit 缓存挂载
- [ ] 创建 .dockerignore 文件
- [ ] 对 CMD/ENTRYPOINT 使用 exec 形式
- [ ] 为服务添加 HEALTHCHECK
- [ ] 固定依赖版本
- [ ] 删除开发依赖
- [ ] 对 apt 使用 --no-install-recommends
- [ ] 考虑语言特定优化
- [ ] 启用 BuildKit 功能

## 测量优化

### 优化前
```bash
docker images myapp
# REPOSITORY   TAG       SIZE
# myapp        latest    1.2GB
```

### 优化后
```bash
docker images myapp-optimized
# REPOSITORY        TAG       SIZE
# myapp-optimized   latest    50MB
```

### 构建时间对比
```bash
time docker build -t myapp .
# real    5m30s

time docker build -t myapp-optimized .
# real    0m45s (带缓存)
```

## 分析工具

### dive - 层分析
```bash
dive myapp:latest
```
- 显示每层大小
- 识别浪费空间
- 建议优化

### docker history
```bash
docker history myapp:latest
```
- 显示每层大小
- 识别大层

### docker scout
```bash
docker scout cves myapp:latest
```
- 扫描漏洞
- 建议基础镜像更新

## 资源

- [Docker 最佳实践](https://docs.docker.com/build/building/best-practices/)
- [BuildKit 文档](https://docs.docker.com/build/buildkit/)
- [多阶段构建](https://docs.docker.com/build/building/multi-stage/)
- [dive - 层浏览器](https://github.com/wagoodman/dive)
