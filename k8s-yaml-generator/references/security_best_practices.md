# Kubernetes 安全最佳实践

用于生产环境的全面 Docker 镜像加固和 Dockerfile 安全指南。

## 目录

1. [Golden Rules](#golden-rules)
2. [基础镜像选择](#基础镜像选择)
3. [用户和权限](#用户和权限)
4. [处理密钥](#处理密钥)
5. [镜像加固](#镜像加固)
6. [构建安全](#构建安全)
7. [容器运行时安全](#容器运行时安全)
8. [扫描和监控](#扫描和监控)

---

## Golden Rules

1. **永远不要使用 `:latest` 标签** —— 始终固定特定版本
2. **永远不要以 root 身份运行** —— 始终创建并使用非 root 用户
3. **永远不要将密钥放入镜像** —— 使用挂载、环境变量或 secrets
4. **保持镜像最小** —— 较小的攻击面 = 更高的安全性
5. **在生产中使用只读根文件系统** —— 防止运行时修改

---

## 基础镜像选择

### 安全等级

| 等级 | 基础镜像 | 说明 | 使用场景 |
|------|----------|------|----------|
| 最高 | `scratch` / `distroless` | 没有包管理器，没有 shell，最小攻击面 | Go、Rust、静态二进制文件 |
| 高 | `alpine` | 小型 (~5MB)，有包管理器 | Node.js、Python、通用 |
| 好 | `slim` / `distroless` | 最小化的标准镜像 | Python、Java |
| 避免 | `ubuntu` / `debian` / `centos` | 大型，完整的操作系统 | 仅在需要时使用 |

### 推荐基础镜像

```dockerfile
# Node.js
FROM node:20-alpine

# Python
FROM python:3.12-slim

# Go
FROM gcr.io/distroless/static-debian12

# Java
FROM eclipse-temurin:21-jre-alpine

# 多阶段构建中的通用构建器
FROM golang:1.21-alpine AS builder
```

---

## 用户和权限

### 创建非 Root 用户

```dockerfile
# Alpine
RUN addgroup -g 1001 -S appgroup && \
    adduser -S appuser -u 1001 -G appgroup

# Debian/Ubuntu
RUN groupadd -r appgroup && \
    useradd -r -g appgroup -u 1001 appuser

# 使用用户
USER appuser
```

### Pod 安全上下文

```yaml
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 1000
    runAsGroup: 3000
    fsGroup: 2000
    seccompProfile:
      type: RuntimeDefault
  containers:
  - name: my-app
    securityContext:
      allowPrivilegeEscalation: false
      readOnlyRootFilesystem: true
      capabilities:
        drop:
        - ALL
```

---

## 处理密钥

### ❌ 永远不要这样做

```dockerfile
# 永远不要将密钥硬编码到 Dockerfile 中
ENV API_KEY=secret123
ENV DATABASE_PASSWORD=mypassword
COPY secrets.txt /app/
```

### ✅ 推荐方法

```dockerfile
# 使用构建参数（仅在构建期间）
ARG DATABASE_URL
ENV DATABASE_URL=$DATABASE_URL

# 或者更好：完全不设置，在运行时挂载
```

### 在 Kubernetes 中

```yaml
# 从 Secret 挂载环境变量
env:
- name: DATABASE_PASSWORD
  valueFrom:
    secretKeyRef:
      name: db-secret
      key: password

# 作为卷挂载 Secret
volumeMounts:
- name: secrets
  mountPath: /app/secrets
  readOnly: true
volumes:
- name: secrets
  secret:
    secretName: my-app-secrets
```

---

## 镜像加固

### 多阶段构建模式

```dockerfile
# syntax=docker/dockerfile:1

# 构建阶段
FROM node:20-alpine AS builder
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build && npm prune --production

# 生产阶段 —— 最小化
FROM node:20-alpine
WORKDIR /app

# 创建非 root 用户
RUN addgroup -g 1001 -S nodejs && \
    adduser -S nodejs -u 1001

# 仅复制必要的产物
COPY --from=builder --chown=nodejs:nodejs /app/node_modules ./node_modules
COPY --from=builder --chown=nodejs:nodejs /app/dist ./dist

USER nodejs
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=3s \
  CMD node -e "require('http').get('http://localhost:3000/health', (r) => process.exit(r.statusCode === 200 ? 0 : 1))"

CMD ["node", "dist/index.js"]
```

### Distroless 模式（最高安全性）

```dockerfile
# Go 示例
FROM golang:1.21-alpine AS builder
WORKDIR /app
COPY . .
RUN CGO_ENABLED=0 go build -ldflags="-s -w" -o main .

FROM gcr.io/distroless/static-debian12:nonroot
WORKDIR /
COPY --from=builder /app/main /main
EXPOSE 8080
USER nonroot:nonroot
ENTRYPOINT ["/main"]
```

---

## 构建安全

### 使用 BuildKit 进行安全构建

```bash
# 启用 BuildKit
export DOCKER_BUILDKIT=1

# 使用 secret 挂载构建（密钥永不进入镜像层）
docker build --secret id=npmrc,src=$HOME/.npmrc -t myapp:latest .

# 使用 SSH 转发构建（用于私有 git 仓库）
docker build --ssh default -t myapp:latest .
```

### Dockerfile 中的 Secret 挂载

```dockerfile
# syntax=docker/dockerfile:1

# 使用 secret 挂载
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc \
    npm ci

# 使用缓存挂载加快构建速度
RUN --mount=type=cache,target=/root/.npm \
    npm ci
```

---

## 容器运行时安全

### 最小权限容器

```yaml
apiVersion: v1
kind: Pod
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 1000
    fsGroup: 2000
    seccompProfile:
      type: RuntimeDefault
  containers:
  - name: app
    image: myapp:1.0.0
    securityContext:
      allowPrivilegeEscalation: false
      readOnlyRootFilesystem: true
      capabilities:
        drop:
        - ALL
    resources:
      requests:
        memory: "128Mi"
        cpu: "100m"
      limits:
        memory: "256Mi"
        cpu: "500m"
    volumeMounts:
    - name: tmp
      mountPath: /tmp
  volumes:
  - name: tmp
    emptyDir: {}
```

---

## 扫描和监控

### 镜像扫描工具

| 工具 | 用途 | 命令 |
|------|------|------|
| Trivy | 漏洞扫描 | `trivy image myapp:latest` |
| Docker Scout | Docker 原生扫描 | `docker scout cves myapp:latest` |
| Snyk | 安全平台 | `snyk container test myapp:latest` |
| Grype | 快速漏洞扫描 | `grype myapp:latest` |

### CI/CD 集成

```yaml
# GitHub Actions 示例
- name: Scan image
  uses: aquasecurity/trivy-action@master
  with:
    image-ref: 'myapp:${{ github.sha }}'
    format: 'sarif'
    output: 'trivy-results.sarif'

- name: Fail on critical vulnerabilities
  uses: aquasecurity/trivy-action@master
  with:
    image-ref: 'myapp:${{ github.sha }}'
    exit-code: '1'
    severity: 'CRITICAL,HIGH'
```

---

## 安全检查清单

- [ ] 使用特定版本标签（不是 `:latest`）
- [ ] 创建并使用非 root 用户
- [ ] 移除或限制容器能力
- [ ] 使用只读根文件系统
- [ ] 不允许特权升级
- [ ] 使用最小的基础镜像
- [ ] 不在镜像中硬编码密钥
- [ ] 使用多阶段构建减少攻击面
- [ ] 启用 seccomp 配置文件
- [ ] 定期扫描镜像漏洞
- [ ] 使用资源限制（CPU/内存）
- [ ] 实施健康检查
