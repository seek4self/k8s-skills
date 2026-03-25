# 容器安全检查清单

Dockerfile 和容器镜像的综合安全检查清单。

## 构建时安全

### 基础镜像安全

- [ ] 使用官方或经过验证的基础镜像
- [ ] 将基础镜像固定到特定标签（不使用 :latest）
- [ ] 对关键应用考虑摘要固定
- [ ] 优先使用最小基础镜像（Alpine、distroless、scratch）
- [ ] 扫描基础镜像的已知漏洞
- [ ] 定期更新基础镜像

### 密钥管理

- [ ] 永远不要在 Dockerfile 中硬编码密钥
- [ ] 不要对敏感数据使用 ENV 或 ARG
- [ ] 使用 Docker 构建密钥（--secret 标志）
- [ ] 对密钥使用运行时配置
- [ ] 扫描意外提交的密钥
- [ ] 使用 .dockerignore 排除密钥文件

### 包管理

- [ ] 固定包版本以获得可重现性
- [ ] 仅安装必要的包（--no-install-recommends）
- [ ] 在同一层清理包管理器缓存
- [ ] 尽可能验证包签名
- [ ] 使用官方包仓库
- [ ] 审计依赖的已知漏洞

### 用户和权限

- [ ] 创建并使用非 root 用户
- [ ] 在 CMD/ENTRYPOINT 前设置 USER 指令
- [ ] 使用高 UID (>10000) 获得更好隔离
- [ ] 使用 COPY --chown 设置正确的文件所有权
- [ ] 不要在容器中使用 sudo
- [ ] 避免特权操作

### 层和文件安全

- [ ] 使用 .dockerignore 排除敏感文件
- [ ] 不要复制不必要的文件（使用特定 COPY）
- [ ] 在同一层删除密钥
- [ ] 不要记录敏感信息
- [ ] 最小化层数
- [ ] 使用多阶段构建排除构建密钥

## 常见漏洞

### SSH/远程访问

- [ ] 不要安装或暴露 SSH（端口 22）
- [ ] 不要安装 telnet、FTP 或其他不安全协议
- [ ] 使用 `docker exec` 进行调试而非 SSH
- [ ] 不要在容器中运行 sshd

### 网络暴露

- [ ] 仅 EXPOSE 必要端口
- [ ] 不要在开发镜像中绑定到 0.0.0.0
- [ ] 对容器间通信使用内部网络
- [ ] 实施适当的防火墙规则
- [ ] 对网络通信使用 TLS

### 文件系统安全

- [ ] 考虑使用只读根文件系统
- [ ] 对临时文件使用 tmpfs
- [ ] 设置正确的文件权限
- [ ] 不要将密钥存储在环境变量中
- [ ] 对敏感数据使用卷挂载

## 运行时安全

### 容器配置

- [ ] 尽可能使用 --read-only 标志运行
- [ ] 删除不必要的能力（--cap-drop）
- [ ] 使用安全配置文件（AppArmor、SELinux）
- [ ] 设置资源限制（CPU、内存）
- [ ] 使用用户命名空间
- [ ] 启用内容信任（DOCKER_CONTENT_TRUST）

### 健康和监控

- [ ] 在 Dockerfile 中实现 HEALTHCHECK
- [ ] 监控容器日志
- [ ] 在 CI/CD 中设置安全扫描
- [ ] 使用运行时安全工具
- [ ] 监控异常行为
- [ ] 实现不包含密钥的适当日志记录

### 网络安全

- [ ] 使用自定义桥接网络
- [ ] 实施网络分段
- [ ] 对 swarm 使用加密覆盖网络
- [ ] 正确配置 DNS
- [ ] 对微服务使用服务网格
- [ ] 实施网络策略

## 镜像仓库安全

### 仓库配置

- [ ] 对内部镜像使用私有仓库
- [ ] 在仓库中启用镜像扫描
- [ ] 实施访问控制
- [ ] 使用镜像签名（Docker Content Trust）
- [ ] 拉取前扫描漏洞
- [ ] 定期更新仓库软件

### 镜像分发

- [ ] 分发前对镜像签名
- [ ] 拉取时验证镜像签名
- [ ] 对仓库通信使用 TLS
- [ ] 实施基于角色的访问控制
- [ ] 审计镜像拉取/推送事件
- [ ] 使用镜像来源元数据

## 安全扫描工具

### 静态分析
- **hadolint** - Dockerfile 检查
- **Checkov** - 策略即代码扫描
- **dockerfilelint** - 最佳实践检查器

### 漏洞扫描
- **Trivy** - 全面漏洞扫描器
- **Snyk** - 依赖漏洞扫描器
- **Clair** - 容器漏洞分析
- **Anchore** - 深度镜像检查

### 运行时安全
- **Falco** - 运行时威胁检测
- **Aqua Security** - 容器安全平台
- **Sysdig** - 容器监控和安全

## 合规和标准

### 行业标准

- [ ] 遵循 CIS Docker 基准
- [ ] 遵守 NIST 指南
- [ ] 遵循 OWASP 容器安全
- [ ] 满足 PCI DSS 要求（如适用）
- [ ] 遵循 SOC 2 控制（如适用）

### 安全策略

- [ ] 记录安全要求
- [ ] 实施安全审查流程
- [ ] 定义事件响应程序
- [ ] 定期安全审计
- [ ] 开发人员安全培训
- [ ] 维护安全文档

## 快速安全改进

### 简单修复

1. **使用特定基础镜像标签**
   ```dockerfile
   FROM alpine:3.21  # 而不是 alpine:latest
   ```

2. **以非 root 身份运行**
   ```dockerfile
   USER appuser
   ```

3. **清理包缓存**
   ```dockerfile
   RUN apk add --no-cache package
   ```

4. **不要暴露不必要的端口**
   ```dockerfile
   # 仅暴露所需的
   EXPOSE 8080
   ```

5. **添加健康检查**
   ```dockerfile
   HEALTHCHECK CMD curl -f http://localhost/ || exit 1
   ```

## 安全检查清单摘要

| 类别 | 关键 | 高 | 中 |
|----------|----------|------|--------|
| 基础镜像 | 使用官方，固定版本 | 扫描 CVE | 定期更新 |
| 密钥 | 永远不在代码中 | 使用密钥管理 | 扫描提交 |
| 用户 | 以非 root 身份运行 | 高 UID | 正确权限 |
| 网络 | 仅使用 TLS | 最小暴露 | 防火墙规则 |
| 运行时 | 删除能力 | 只读文件系统 | 资源限制 |

## 资源

- [CIS Docker 基准](https://www.cisecurity.org/benchmark/docker)
- [OWASP Docker 安全](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html)
- [NIST 容器安全指南](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-190.pdf)
- [Docker 安全最佳实践](https://docs.docker.com/develop/security-best-practices/)
