# 多阶段 Docker 构建

## 概述

多阶段构建允许您在 Dockerfile 中使用多个 FROM 语句。每个 FROM 指令可以使用不同的基础镜像，每个都开始一个新的构建阶段。您可以有选择地将制品从一个阶段复制到另一个阶段，留下您不希望在最终镜像中出现的内容。

**优势：**
- **更小的镜像：** 50-85% 的尺寸缩减
- **关注点分离：** 构建环境与运行环境分离
- **更好的安全性：** 生产镜像中没有构建工具
- **更快的部署：** 更小的镜像传输更快
- **更干净的构建：** 不需要手动清理脚本

## 基本语法

```dockerfile
# syntax=docker/dockerfile:1

# 阶段 1：命名为 "builder"
FROM golang:1.21-alpine AS builder
WORKDIR /app
COPY . .
RUN go build -o myapp

# 阶段 2：最终生产镜像
FROM alpine:3.21
COPY --from=builder /app/myapp /usr/local/bin/
CMD ["myapp"]
```

## 阶段命名

### 显式名称（推荐）

```dockerfile
# 显式命名阶段以提高清晰度
FROM node:20 AS dependencies
RUN npm install

FROM node:20 AS builder
COPY --from=dependencies /app/node_modules ./node_modules
RUN npm run build

FROM node:20-alpine AS production
COPY --from=builder /app/dist ./dist
```

### 数字引用（不太清晰）

```dockerfile
# 通过数字引用前一阶段（从 0 开始索引）
FROM node:20
RUN npm install

FROM node:20
COPY --from=0 /app/node_modules ./node_modules
RUN npm run build

FROM node:20-alpine
COPY --from=1 /app/dist ./dist
```

## 常见模式

### 模式 1：构建与运行时分离

**用例：** 编译型语言（Go、Rust、C++、Java）

```dockerfile
# 构建阶段
FROM golang:1.21-alpine AS builder
WORKDIR /app
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 GOOS=linux go build -a -ldflags="-s -w" -o main .

# 运行阶段
FROM scratch
COPY --from=builder /app/main /main
ENTRYPOINT ["/main"]
```

**尺寸影响：**
- 构建阶段：~300MB
- 最终镜像：~8MB
- **缩减：97%**

### 模式 2：依赖安装

**用例：** 将依赖安装与应用程序代码分离

```dockerfile
# 依赖阶段
FROM node:20-alpine AS deps
WORKDIR /app
COPY package*.json ./
RUN npm ci --only=production

# 构建阶段
FROM node:20-alpine AS builder
WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY . .
RUN npm run build

# 生产阶段
FROM node:20-alpine AS runner
WORKDIR /app
COPY --from=builder /app/dist ./dist
COPY --from=deps /app/node_modules ./node_modules
CMD ["node", "dist/index.js"]
```

**优势：**
- 缓存的依赖层（仅在 package.json 更改时重新构建）
- 最终镜像中只有生产依赖
- 更快的构建与层缓存

### 模式 3：测试阶段

**用例：** 运行测试而不将测试依赖包含在最终镜像中

```dockerfile
# 依赖阶段
FROM python:3.12-slim AS deps
WORKDIR /app
COPY requirements.txt requirements-dev.txt ./
RUN pip install --user -r requirements.txt

# 测试阶段
FROM deps AS test
RUN pip install --user -r requirements-dev.txt
COPY . .
RUN pytest tests/

# 生产阶段
FROM python:3.12-slim AS production
WORKDIR /app
COPY --from=deps /root/.local /root/.local
COPY . .
ENV PATH=/root/.local/bin:$PATH
CMD ["python", "app.py"]
```

**使用测试构建：**
```bash
docker build --target test -t myapp:test .
```

**构建生产环境（测试会自动在此阶段前运行）：**
```bash
docker build -t myapp:latest .
```

### 模式 4：多架构

**用例：** 为不同平台构建

```dockerfile
FROM --platform=$BUILDPLATFORM golang:1.21-alpine AS builder
ARG TARGETARCH
ARG TARGETOS
WORKDIR /app
COPY . .
RUN GOOS=$TARGETOS GOARCH=$TARGETARCH go build -o app

FROM alpine:3.21
COPY --from=builder /app/app /app
ENTRYPOINT ["/app"]
```

```bash
docker buildx build --platform linux/amd64,linux/arm64 -t myapp:latest .
```

### 模式 5：开发与生产

**用例：** 为开发和生产提供不同的镜像

```dockerfile
# 带通用依赖的基础阶段
FROM node:20-alpine AS base
WORKDIR /app
COPY package*.json ./
RUN npm ci

# 开发阶段
FROM base AS development
ENV NODE_ENV=development
COPY . .
CMD ["npm", "run", "dev"]

# 构建阶段
FROM base AS builder
COPY . .
RUN npm run build

# 生产阶段
FROM node:20-alpine AS production
ENV NODE_ENV=production
WORKDIR /app
COPY --from=builder /app/dist ./dist
COPY --from=builder /app/node_modules ./node_modules
CMD ["node", "dist/server.js"]
```

**为开发构建：**
```bash
docker build --target development -t myapp:dev .
```

**为生产构建：**
```bash
docker build --target production -t myapp:prod .
```

## 语言特定示例

### Node.js (Next.js)

```dockerfile
# syntax=docker/dockerfile:1

# 依赖阶段
FROM node:20-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

# 构建阶段
FROM node:20-alpine AS builder
WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY . .
RUN npm run build

# 运行阶段
FROM node:20-alpine AS runner
WORKDIR /app
ENV NODE_ENV=production
RUN addgroup --system --gid 1001 nodejs
RUN adduser --system --uid 1001 nextjs
COPY --from=builder --chown=nextjs:nodejs /app/.next ./.next
COPY --from=builder /app/node_modules ./node_modules
COPY --from=builder /app/package.json ./package.json
COPY --from=builder /app/public ./public
USER nextjs
EXPOSE 3000
CMD ["npm", "start"]
```

### Python (Django/FastAPI)

```dockerfile
# syntax=docker/dockerfile:1

# 构建阶段
FROM python:3.12-slim AS builder
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    postgresql-dev \
    && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip wheel --no-cache-dir --no-deps --wheel-dir /app/wheels -r requirements.txt

# 运行阶段
FROM python:3.12-slim AS runner
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends \
    postgresql-client \
    && rm -rf /var/lib/apt/lists/*
COPY --from=builder /app/wheels /wheels
RUN pip install --no-cache /wheels/*
COPY . .
RUN useradd -m -u 1001 appuser
USER appuser
EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0"]
```

### Go (最小化)

```dockerfile
# syntax=docker/dockerfile:1

# 构建阶段
FROM golang:1.21-alpine AS builder
WORKDIR /app
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 GOOS=linux go build -a -installsuffix cgo -ldflags="-s -w" -o main .

# 运行阶段 (scratch = 0 字节基础)
FROM scratch
COPY --from=builder /app/main /main
COPY --from=builder /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/
USER 1001:1001
ENTRYPOINT ["/main"]
```

### Java (Spring Boot)

```dockerfile
# syntax=docker/dockerfile:1

# 依赖阶段
FROM eclipse-temurin:21-jdk-jammy AS deps
WORKDIR /app
COPY mvnw pom.xml ./
COPY .mvn .mvn
RUN ./mvnw dependency:go-offline

# 构建阶段
FROM deps AS builder
COPY src ./src
RUN ./mvnw clean package -DskipTests

# 提取阶段（用于分层 JAR）
FROM builder AS extractor
WORKDIR /app
RUN java -Djarmode=layertools -jar target/*.jar extract --destination target/extracted

# 运行阶段
FROM eclipse-temurin:21-jre-jammy AS runner
WORKDIR /app
RUN useradd -m -u 1001 appuser
USER appuser
COPY --from=extractor /app/target/extracted/dependencies/ ./
COPY --from=extractor /app/target/extracted/spring-boot-loader/ ./
COPY --from=extractor /app/target/extracted/snapshot-dependencies/ ./
COPY --from=extractor /app/target/extracted/application/ ./
EXPOSE 8080
ENTRYPOINT ["java", "org.springframework.boot.loader.launch.JarLauncher"]
```

## 高级技术

### 从外部镜像复制

```dockerfile
# 从官方镜像复制
FROM alpine:3.21 AS production
COPY --from=nginx:alpine /usr/share/nginx/html /usr/share/nginx/html
COPY --from=myregistry/common:latest /app/lib /app/lib
```

### 条件阶段 (BuildKit)

```dockerfile
# syntax=docker/dockerfile:1
ARG BUILD_ENV=production

FROM node:20 AS development
ENV NODE_ENV=development
CMD ["npm", "run", "dev"]

FROM node:20-alpine AS production
ENV NODE_ENV=production
CMD ["node", "dist/server.js"]

FROM ${BUILD_ENV} AS final
```

```bash
docker build --build-arg BUILD_ENV=development -t myapp:dev .
docker build --build-arg BUILD_ENV=production -t myapp:prod .
```

### 并行阶段

```dockerfile
# syntax=docker/dockerfile:1

# 独立阶段并行运行
FROM alpine AS fetch-config
RUN wget https://example.com/config.json -O /config.json

FROM alpine AS fetch-data
RUN wget https://example.com/data.csv -O /data.csv

# 最终阶段等待两者完成
FROM alpine AS final
COPY --from=fetch-config /config.json /app/
COPY --from=fetch-data /data.csv /app/
```

## 构建优化

### 针对特定阶段

```bash
# 仅构建到特定阶段
docker build --target builder -t myapp:builder .

# 用于调试
docker run -it myapp:builder /bin/sh
```

### 与多阶段配合的缓存挂载

```dockerfile
# syntax=docker/dockerfile:1

FROM golang:1.21-alpine AS builder
WORKDIR /app
COPY go.mod go.sum ./
RUN --mount=type=cache,target=/go/pkg/mod \
    go mod download
COPY . .
RUN --mount=type=cache,target=/go/pkg/mod \
    --mount=type=cache,target=/root/.cache/go-build \
    go build -o app

FROM alpine:3.21
COPY --from=builder /app/app /app
CMD ["/app"]
```

## 最佳实践

### 1. 逻辑顺序排列阶段

```dockerfile
# 依赖项 → 构建器 → 测试 → 生产
FROM node:20 AS deps
# 安装依赖

FROM deps AS builder
# 构建应用

FROM builder AS test
# 运行测试

FROM node:20-alpine AS production
# 最小化运行时
```

### 2. 清晰命名阶段

```dockerfile
# 好的命名
FROM golang:1.21 AS compiler
FROM alpine:3.21 AS runtime

# 不好的命名
FROM golang:1.21 AS stage1
FROM alpine:3.21 AS stage2
```

### 3. 最小化最终阶段

```dockerfile
# 仅复制所需内容
COPY --from=builder /app/binary /app/binary

# 不要复制不必要的文件
# 不好: COPY --from=builder /app /app
```

### 4. 每个阶段使用特定的基础镜像

```dockerfile
# 构建使用 JDK
FROM eclipse-temurin:21-jdk-jammy AS builder

# 运行使用 JRE（更小）
FROM eclipse-temurin:21-jre-jammy AS runner
```

### 5. 记录阶段说明

```dockerfile
# syntax=docker/dockerfile:1

# 阶段 1：安装并缓存依赖
FROM node:20-alpine AS deps
WORKDIR /app
COPY package*.json ./
RUN npm ci

# 阶段 2：使用依赖构建应用
FROM deps AS builder
COPY . .
RUN npm run build

# 阶段 3：最小化生产运行时
FROM node:20-alpine AS production
ENV NODE_ENV=production
WORKDIR /app
COPY --from=builder /app/dist ./dist
CMD ["node", "dist/server.js"]
```

## 常见陷阱

### 1. 不使用阶段名称

```dockerfile
# 难以维护
FROM node:20
COPY --from=0 /app/node_modules ./node_modules

# 更好的方式
FROM node:20 AS deps
COPY --from=deps /app/node_modules ./node_modules
```

### 2. 复制整个阶段

```dockerfile
# 不好 - 复制所有内容包括构建工具
COPY --from=builder /app /app

# 好 - 仅复制制品
COPY --from=builder /app/dist /app/dist
```

### 3. 不利用缓存

```dockerfile
# 不好 - 在安装前复制所有内容
COPY . .
RUN npm install

# 好 - 先安装依赖（缓存）
COPY package*.json ./
RUN npm install
COPY . .
```

## 故障排除

### 检查阶段大小

```bash
# 使用特定目标构建
docker build --target builder -t myapp:builder .
docker build --target production -t myapp:production .

# 比较大小
docker images | grep myapp
```

### 调试中间阶段

```bash
# 构建到特定阶段
docker build --target builder -t debug:builder .

# 运行并检查
docker run -it debug:builder /bin/sh
```

### 查看构建过程

```bash
# 启用带进度的 BuildKit
DOCKER_BUILDKIT=1 docker build --progress=plain .

# 查看所有阶段及其时间
```

## 参考

- [Docker 多阶段构建文档](https://docs.docker.com/build/building/multi-stage/)
- [多阶段构建示例](https://docs.docker.com/get-started/docker-concepts/building-images/multi-stage-builds/)
- [BuildKit 功能](https://docs.docker.com/build/buildkit/)
