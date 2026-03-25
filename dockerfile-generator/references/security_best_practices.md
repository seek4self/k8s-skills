# Dockerfile 安全最佳实践

## 概述

本指南提供编写安全 Dockerfile 的全面安全最佳实践。容器化应用程序时，安全应是首要考虑因素。

## 目录

1. [基础镜像安全](#基础镜像安全)
2. [用户管理](#用户管理)
3. [密钥管理](#密钥管理)
4. [依赖管理](#依赖管理)
5. [攻击面缩减](#攻击面缩减)
6. [漏洞扫描](#漏洞扫描)

## 基础镜像安全

### 使用特定标签

**问题：** 使用 `:latest` 标签可能导致不可预测的构建和安全漏洞。

```dockerfile
# 不好 - 不可预测，可能拉取易受攻击的版本
FROM node:latest

# 好 - 特定版本
FROM node:20-alpine

# 更好 - 带摘要的特定版本以获得可重现性
FROM node:20-alpine@sha256:2c6c59cf4d34d4f937ddfcf33bab9d8bbad8658d1b9de7b97622566a52167f5b
```

### 使用最小基础镜像

**原则：** 较小的镜像攻击向量更少。

```dockerfile
# 大攻击面 (>1GB)
FROM ubuntu:22.04

# 中等攻击面 (~200MB)
FROM node:20

# 小攻击面 (~50MB)
FROM node:20-alpine

# 最小攻击面 (~2MB 用于 Go 应用)
FROM gcr.io/distroless/static-debian12
```

**推荐基础镜像：**
- **Alpine Linux：** 最小 Linux 发行版（~5MB 基础）
- **Distroless：** Google 的最小容器镜像（无 shell、包管理器）
- **Scratch：** 空基础镜像（仅用于静态二进制文件）

### 扫描基础镜像

```bash
# 使用 Trivy 扫描基础镜像
trivy image node:20-alpine

# 使用 Snyk
snyk container test node:20-alpine

# 使用 Docker Scout
docker scout cves node:20-alpine
```

## 用户管理

### 永远不要以 Root 身份运行

**问题：** 如果以 root 身份运行，容器被入侵时攻击者可以获得完全系统访问权限。

```dockerfile
# 不好 - 以 root 身份运行（默认）
FROM node:20-alpine
COPY . /app
CMD ["node", "server.js"]

# 好 - 创建并使用非 root 用户
FROM node:20-alpine
RUN addgroup -g 1001 -S nodejs && \
    adduser -S nodejs -u 1001
COPY --chown=nodejs:nodejs . /app
USER nodejs
CMD ["node", "server.js"]
```

### 用户创建模式

**Alpine Linux：**
```dockerfile
RUN addgroup -g 1001 -S appgroup && \
    adduser -S appuser -u 1001 -G appgroup
USER appuser
```

**Debian/Ubuntu：**
```dockerfile
RUN useradd -m -u 1001 appuser
USER appuser
```

**Distroless（内置 nonroot 用户）：**
```dockerfile
FROM gcr.io/distroless/static-debian12
USER nonroot:nonroot
```

### 设置正确的文件权限

```dockerfile
# 带所有权复制
COPY --chown=appuser:appuser . /app

# 确保可执行文件具有正确权限
RUN chmod +x /app/entrypoint.sh
```

## 密钥管理

### 永远不要硬编码密钥

```dockerfile
# 不好 - 硬编码密钥
ENV API_KEY=sk_live_abc123
ENV DATABASE_PASSWORD=password123

# 好 - 使用运行时环境变量
ENV API_KEY=""
ENV DATABASE_PASSWORD=""
```

### 使用构建密钥 (BuildKit)

```dockerfile
# 在构建期间挂载密钥（永不存储在镜像层中）
# syntax=docker/dockerfile:1
FROM alpine
RUN --mount=type=secret,id=api_key \
    API_KEY=$(cat /run/secrets/api_key) && \
    echo "Configuring with API key..." && \
    # 在这里使用 API_KEY
    rm -f /run/secrets/api_key
```

**构建命令：**
```bash
docker build --secret id=api_key,src=.env .
```

### 避免密钥留在层中

```dockerfile
# 不好 - 密钥保留在镜像历史中
FROM alpine
RUN echo "SECRET_KEY=abc123" > /app/config
RUN rm /app/config  # 密钥仍在前一层中！

# 好 - 使用多阶段构建或构建密钥
FROM alpine
RUN --mount=type=secret,id=config \
    cat /run/secrets/config > /app/config && \
    process_config && \
    rm /app/config
```

## 依赖管理

### 固定依赖版本

```dockerfile
# 不好 - 未固定的版本
RUN apt-get install -y curl git

# 好 - 固定的版本
RUN apt-get install -y \
    curl=7.81.0-1ubuntu1.16 \
    git=1:2.34.1-1ubuntu1.11
```

**Node.js：**
```dockerfile
# 使用 package-lock.json 或 yarn.lock
COPY package*.json ./
RUN npm ci  # 使用 lock 文件
```

**Python：**
```dockerfile
# 在 requirements.txt 中固定版本
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
```

**Go：**
```dockerfile
# go.sum 确保可重现的构建
COPY go.mod go.sum ./
RUN go mod download
```

### 清理包管理器缓存

```dockerfile
# Alpine (apk)
RUN apk add --no-cache curl

# Debian/Ubuntu (apt)
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Node.js (npm)
RUN npm ci && npm cache clean --force

# Python (pip)
RUN pip install --no-cache-dir -r requirements.txt
```

## 攻击面缩减

### 最小化安装的包

```dockerfile
# 不好 - 安装不必要的包
RUN apt-get install -y \
    curl \
    wget \
    vim \
    sudo \
    ssh

# 好 - 仅必需的包
RUN apt-get install -y --no-install-recommends \
    curl \
    ca-certificates
```

### 使用多阶段构建

```dockerfile
# 构建阶段 - 可以包含构建工具
FROM golang:1.21-alpine AS builder
RUN apk add --no-cache git make
COPY . .
RUN make build

# 生产阶段 - 最小运行时
FROM alpine:3.21
COPY --from=builder /app/binary /app/binary
CMD ["/app/binary"]
```

### 删除构建依赖

```dockerfile
# 在同一层中安装、使用和删除
RUN apk add --no-cache --virtual .build-deps \
    gcc \
    musl-dev \
    && pip install --no-cache-dir -r requirements.txt \
    && apk del .build-deps
```

### 禁用不必要的服务

```dockerfile
# 不要包含 SSH、telnet 或其他服务
# 使用 docker exec 进行调试
```

## 网络安全

### 仅暴露必要的端口

```dockerfile
# 记录暴露的端口
EXPOSE 8080

# 不要暴露不必要的端口
# 不好: EXPOSE 22 (SSH)
# 不好: EXPOSE 3306 (MySQL in app container)
```

### 使用非特权端口

```dockerfile
# 好 - 使用端口 > 1024（不需要 root）
EXPOSE 8080

# 避免特权端口 (< 1024)
# EXPOSE 80  # 需要 root
```

## 漏洞扫描

### 将扫描集成到 CI/CD

```yaml
# GitHub Actions 示例
- name: Scan Docker image
  uses: aquasecurity/trivy-action@master
  with:
    image-ref: myapp:latest
    format: 'sarif'
    output: 'trivy-results.sarif'
```

### 定期更新镜像

```dockerfile
# 定期重建镜像以获取安全补丁
FROM node:20-alpine  # Alpine 频繁发布安全更新
```

### 扫描密钥

```bash
# 使用 gitleaks 或 trufflehog
docker run -v $(pwd):/path zricethezav/gitleaks:latest detect --source=/path

# 使用 hadolint 检测一些密钥模式
hadolint Dockerfile
```

## 安全检查清单

- [ ] 使用特定基础镜像标签（不使用 `:latest`）
- [ ] 使用最小基础镜像（Alpine, distroless）
- [ ] 创建并使用非 root 用户
- [ ] 永远不要硬编码密钥
- [ ] 对敏感数据使用构建密钥
- [ ] 固定依赖版本
- [ ] 清理包管理器缓存
- [ ] 最小化安装的包
- [ ] 使用多阶段构建
- [ ] 仅暴露必要的端口
- [ ] 扫描镜像漏洞
- [ ] 定期更新基础镜像
- [ ] 对服务使用 HEALTHCHECK
- [ ] 使用 hadolint 和 Checkov 验证

## 常见漏洞

### CVE 相关问题

1. **过时的基础镜像：** 定期重建
2. **已知易受攻击的包：** 扫描并更新
3. **缺少安全补丁：** 使用最新的补丁版本

### 配置问题

1. **以 root 身份运行：** 创建非 root 用户
2. **暴露密钥：** 使用构建密钥或运行时配置
3. **不必要的包：** 最小化攻击面
4. **缺少健康检查：** 添加 HEALTHCHECK 指令

## 安全工具

- **Trivy：** 全面的漏洞扫描器
- **Snyk：** 安全扫描和监控
- **Checkov：** 策略即代码安全扫描
- **hadolint：** 带有安全规则的 Dockerfile 检查
- **Docker Scout：** Docker 的官方安全工具
- **Clair：** 容器漏洞分析
- **Anchore：** 容器安全和合规

## 参考

- [Docker 安全最佳实践](https://docs.docker.com/develop/security-best-practices/)
- [CIS Docker 基准](https://www.cisecurity.org/benchmark/docker)
- [OWASP Docker 安全备忘单](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html)
- [Snyk Docker 安全最佳实践](https://snyk.io/learn/docker-security/)
