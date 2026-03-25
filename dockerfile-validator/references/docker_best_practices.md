# Docker 最佳实践参考

本文档基于 Docker 官方文档和行业标准的当前建议，总结官方 Docker 最佳实践。

## 一般原则

### 1. 创建临时容器
- 容器应尽可能无状态和临时
- 应能够停止、销毁和重新创建，只需最小设置
- 符合十二要素应用方法论

### 2. 理解构建上下文
- 使用 `.dockerignore` 排除不必要的文件
- 保持上下文大小最小化以加快构建
- 不要在上下文中包含密钥或敏感数据

### 3. 使用多阶段构建
- 将构建依赖与运行时分离
- 显著减小最终镜像大小
- 通过最小化攻击面提高安全性

### 4. 每个容器一个关注点
- 每个容器应解决单一关注点
- 使容器更可重用且易于扩展
- 简化调试和更新

## Dockerfile 指令最佳实践

### FROM

**使用特定标签，不要使用 :latest**
```dockerfile
# 不好
FROM node:latest

# 好
FROM node:21-alpine

# 更好
FROM node:21-alpine@sha256:abc123...
```

**选择最小基础镜像**
- Alpine Linux：~5 MB 基础（相比 Ubuntu 的 ~80 MB）
- Distroless：无 shell、包管理器（最小攻击面）
- Scratch：绝对最小（用于静态二进制文件）

**优先使用官方镜像**
- 寻找"Official Image"或"Verified Publisher"徽章
- 官方镜像得到维护并定期更新

### RUN

**链式命令以减少层数**
```dockerfile
# 不好 - 创建 4 层
RUN apt-get update
RUN apt-get install -y curl
RUN apt-get install -y vim
RUN curl -sL https://example.com/script.sh | bash

# 好 - 创建 1 层
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    vim \
    && rm -rf /var/lib/apt/lists/* \
    && curl -sL https://example.com/script.sh | bash
```

**在同一层清理**
```dockerfile
# 包管理器缓存必须在同一 RUN 中删除
RUN apt-get update && apt-get install -y \
    package1 \
    package2 \
    && rm -rf /var/lib/apt/lists/*

# Alpine 方式
RUN apk add --no-cache package1 package2
```

**对 apt 使用 --no-install-recommends**
```dockerfile
RUN apt-get install -y --no-install-recommends package
```

**固定包版本**
```dockerfile
# apt 方式
RUN apt-get install -y package=1.2.3-1

# apk 方式
RUN apk add package=1.2.3-r0

# pip 方式
RUN pip install package==1.2.3
```

**对多行参数排序**
```dockerfile
RUN apt-get update && apt-get install -y \
    curl \
    git \
    vim \
    wget \
    && rm -rf /var/lib/apt/lists/*
```

**对管道使用 pipefail**
```dockerfile
RUN set -o pipefail && wget -O - https://example.com | wc -l > /number
```

### COPY vs ADD

**优先使用 COPY 而非 ADD**
```dockerfile
# 对文件和目录使用 COPY
COPY app.py /app/

# 仅对自动提取或远程 URL 使用 ADD
ADD https://example.com/file.tar.gz /tmp/
```

**使用 COPY --chown 避免额外层**
```dockerfile
# 不好 - 创建额外层
COPY app.py /app/
RUN chown user:user /app/app.py

# 好 - 单层
COPY --chown=user:user app.py /app/
```

### WORKDIR

**使用绝对路径**
```dockerfile
# 不好
WORKDIR app

# 好
WORKDIR /app
```

**不要使用 RUN cd**
```dockerfile
# 不好
RUN cd /app && npm install

# 好
WORKDIR /app
RUN npm install
```

### USER

**不要以 root 身份运行**
```dockerfile
# 创建用户
RUN groupadd -r appuser && useradd -r -g appuser appuser

# Alpine 方式
RUN addgroup -g 1001 -S appuser && adduser -S appuser -u 1001

# 切换到用户
USER appuser
```

**使用高 UID (>10000) 获得更好安全性**
```dockerfile
RUN useradd -u 10001 -m appuser
USER appuser
```

### CMD 和 ENTRYPOINT

**对正确信号处理使用 exec 形式**
```dockerfile
# 不好 - shell 形式（不处理信号）
CMD python app.py

# 好 - exec 形式
CMD ["python", "app.py"]
```

**组合 ENTRYPOINT 和 CMD**
```dockerfile
# ENTRYPOINT 定义可执行文件
ENTRYPOINT ["python"]

# CMD 提供默认参数（可被覆盖）
CMD ["app.py"]
```

### EXPOSE

**记录端口，即使它不发布**
```dockerfile
EXPOSE 8080
EXPOSE 443
```

### HEALTHCHECK

**为服务添加健康检查**
```dockerfile
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8080/health || exit 1
```

### LABEL

**添加元数据**
```dockerfile
LABEL org.opencontainers.image.authors="team@example.com"
LABEL org.opencontainers.image.version="1.0.0"
LABEL org.opencontainers.image.description="Application description"
```

## 构建优化

### 层缓存

**按更改频率从低到高排序指令**
```dockerfile
# 1. 基础镜像（很少更改）
FROM node:21-alpine

# 2. 系统包（很少更改）
RUN apk add --no-cache curl

# 3. 依赖（偶尔更改）
COPY package*.json ./
RUN npm ci

# 4. 源代码（频繁更改）
COPY . .
```

### 多阶段构建

**分离构建和运行时**
```dockerfile
# 构建阶段
FROM node:21 AS builder
WORKDIR /app
COPY package*.json ./
RUN npm install
COPY . .
RUN npm run build

# 运行时阶段
FROM node:21-alpine
COPY --from=builder /app/dist /app
CMD ["node", "/app/index.js"]
```

### BuildKit 功能

**启用现代功能**
```dockerfile
# syntax=docker/dockerfile:1

# 使用缓存挂载
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install -r requirements.txt

# 使用密钥挂载（密钥不在最终镜像中）
RUN --mount=type=secret,id=aws,target=/root/.aws/credentials \
    aws s3 cp s3://bucket/file .
```

## 安全最佳实践

### 1. 扫描镜像
```bash
docker scan myimage:tag
# 或
trivy image myimage:tag
```

### 2. 使用最小基础镜像
- 更少的包 = 更少的漏洞
- Alpine、distroless 或 scratch

### 3. 不要在镜像中存储密钥
```dockerfile
# 不好
ENV DATABASE_PASSWORD=secret123

# 好 - 使用运行时配置或密钥
# 在运行时传递：docker run -e DATABASE_PASSWORD=...
```

### 4. 以非 Root 身份运行
```dockerfile
USER appuser
```

### 5. 使用只读文件系统
```bash
docker run --read-only myimage
```

### 6. 限制能力
```bash
docker run --cap-drop=ALL --cap-add=NET_BIND_SERVICE myimage
```

## 常见反模式

### ❌ 使用 :latest 标签
- 不可预测
- 不可重现
- 可能突然中断

### ❌ 不清理包缓存
```dockerfile
# 缺少清理使镜像增加数百 MB
RUN apt-get update && apt-get install -y package
# 缺少：&& rm -rf /var/lib/apt/lists/*
```

### ❌ 以 root 身份运行
- 安全风险
- 违反最小权限原则

### ❌ 安装不必要的包
```dockerfile
# 臃肿的镜像
RUN apt-get install -y vim nano emacs curl wget
```

### ❌ 使用 ADD 而非 COPY
- ADD 有隐式行为
- 可能意外提取归档

### ❌ 在非多阶段上下文中使用多个 FROM
- 造成困惑
- 正确使用多阶段构建

## 资源

- [官方 Docker 最佳实践](https://docs.docker.com/build/building/best-practices/)
- [Dockerfile 参考](https://docs.docker.com/reference/dockerfile/)
- [Docker 安全最佳实践](https://docs.docker.com/develop/security-best-practices/)
- [多阶段构建](https://docs.docker.com/build/building/multi-stage/)
