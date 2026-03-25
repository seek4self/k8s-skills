# K8s Skills for Claude Code

这是一个为 Claude Code 开发的 Kubernetes 相关技能集合，包含 YAML 生成、验证、调试以及 Dockerfile 生成和验证等功能。

## 技能列表

### 1. k8s-debug
Kubernetes 调试技能，帮助诊断和解决 Pod、网络、存储等问题。

**功能：**
- Pod 诊断（CrashLoopBackOff、Pending、ImagePullBackOff）
- 网络故障排除（DNS、Service、NetworkPolicy）
- 集群健康检查
- 存储问题排查

### 2. k8s-yaml-generator
Kubernetes YAML 生成器，生成生产就绪的资源清单。

**功能：**
- Deployment、Service、ConfigMap、Secret 生成
- StatefulSet、DaemonSet、Job、CronJob 生成
- Ingress、NetworkPolicy、RBAC 生成
- 安全加固配置

### 3. k8s-yaml-validator
Kubernetes YAML 验证器，检查资源清单的正确性和最佳实践。

**功能：**
- YAML 语法验证
- Kubernetes 模式验证
- 安全最佳实践检查
- CRD 支持

### 4. k8s-status-monitor
Kubernetes 服务状态监控技能，查看 Pod、Deployment、Service 的详细状态和资源使用情况。

**功能：**
- Pod 状态查看（运行状态、容器状态、重启次数）
- 资源使用监控（CPU、内存）
- Deployment 状态查看（副本分布、滚动更新进度）
- Service 状态查看（端点、后端 Pod）
- 命名空间整体概览

### 5. dockerfile-generator
Dockerfile 生成器，为多语言应用生成优化的 Dockerfile。

**功能：**
- Node.js、Python、Go、Java 等语言支持
- 多阶段构建
- 安全加固
- 最佳实践应用

### 6. dockerfile-validator
Dockerfile 验证器，检查 Dockerfile 的质量和安全性。

**功能：**
- 语法和最佳实践检查
- 安全漏洞扫描
- 优化建议
- 合规性检查

## 使用方式

这些技能设计用于 Claude Code 技能系统。每个技能目录包含：
- `SKILL.md` - 技能定义和使用说明
- `references/` - 参考文档和最佳实践
- `scripts/` - 辅助脚本
- `examples/` - 示例文件

## 语言

所有技能文档和参考材料均为中文。

## 来源

这些技能最初从 Anthropic 的 devops-skills 插件中提取并翻译成中文。

## License

MIT
