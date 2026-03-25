---
name: k8s-debug
description: 诊断并修复 Kubernetes Pod 故障，包括 CrashLoopBackOff、Pending 状态、DNS 问题、网络、存储和部署滚动更新失败等问题。
---

# Kubernetes 调试技能

## 概述

用于调试 Kubernetes 集群、工作负载、网络和存储的系统化工具包，采用确定性、安全优先的工作流程。

## 触发短语

当请求类似于以下内容时使用此技能：
- "我的 Pod 处于 `CrashLoopBackOff` 状态，帮我找出根本原因。"
- "Service DNS 在一个 Pod 中可以工作，但在另一个中不行。"
- "Deployment 滚动更新卡住了。"
- "Pod 处于 `Pending` 状态且无法调度。"
- "集群健康状态在一次变更后看起来变差了。"
- "PVC 处于 Pending 状态，Pod 无法挂载存储。"

## 前置条件

从技能目录（`devops-skills-plugin/skills/k8s-debug`）运行，以便相对脚本路径按编写的方式工作。

### 必需
- 已安装并配置 `kubectl`。
- 活跃的集群上下文。
- 对命名空间、Pod、事件、服务和节点的读取访问权限。

快速预检：

```bash
kubectl config current-context
kubectl auth can-i get pods -A
kubectl auth can-i get events -A
kubectl get ns
```

### 可选但推荐
- `jq`，用于在 `./scripts/cluster_health.sh` 中进行更精确的过滤。
- 指标 API（`metrics-server`），用于 `kubectl top`。
- 容器内调试工具（`nslookup`、`getent`、`curl`、`wget`、`ip`），用于深度网络测试。

回退行为：
- 如果可选工具缺失，脚本会继续执行并打印警告，输出会减少。
- 如果 `kubectl top` 不可用，继续使用 `kubectl describe` 和事件。

## 何时使用此技能

将此技能用于：
- Pod 故障（CrashLoopBackOff、ImagePullBackOff、Pending、OOMKilled）
- 服务连接性或 DNS 解析问题
- 网络策略或 ingress 问题
- 卷和存储挂载失败
- Deployment 滚动更新问题
- 集群健康或性能下降
- 资源耗尽（CPU/内存）
- 配置问题（ConfigMaps、Secrets、RBAC）

## 破坏性命令的安全规则

默认模式是首先进行只读诊断。只有在确认影响范围和回滚方案后才执行破坏性命令。

需要明确确认的命令：
- `kubectl delete pod ... --force --grace-period=0`
- `kubectl drain ...`
- `kubectl rollout restart ...`
- `kubectl rollout undo ...`
- `kubectl debug ... --copy-to=...`

在执行破坏性操作之前：
```bash
# 快照当前状态用于回滚和事件记录
kubectl get deploy,rs,pod,svc -n <namespace> -o wide
kubectl get pod <pod-name> -n <namespace> -o yaml > before-<pod-name>.yaml
kubectl get events -n <namespace> --sort-by='.lastTimestamp' > before-events.txt
```

## 参考导航图

仅加载观察到的症状所需的部分。

| 症状/需求 | 打开 | 起始章节 |
| --- | --- | --- |
| 需要端到端诊断路径 | `./references/troubleshooting_workflow.md` | `常规调试工作流` |
| Pod 状态为 `Pending`、`CrashLoopBackOff` 或 `ImagePullBackOff` | `./references/troubleshooting_workflow.md` | `Pod 生命周期故障排除` |
| 服务可达性或 DNS 故障 | `./references/troubleshooting_workflow.md` | `网络故障排除工作流` |
| 节点压力或性能下降 | `./references/troubleshooting_workflow.md` | `资源和性能工作流` |
| PVC / PV / storage class 问题 | `./references/troubleshooting_workflow.md` | `存储故障排除工作流` |
| 快速症状到修复查找 | `./references/common_issues.md` | 匹配的问题标题 |
| 已知问题的事后修复选项 | `./references/common_issues.md` | `解决方案` 章节 |

## 脚本概述

| 脚本 | 用途 | 必需参数 | 可选参数 | 输出 | 回退行为 |
| --- | --- | --- | --- | --- | --- |
| `./scripts/cluster_health.sh` | 集群范围的健康快照（节点、工作负载、事件、常见故障状态） | 无 | `--strict`、`K8S_REQUEST_TIMEOUT` 环境变量 | 分段报告到 stdout | 在检查失败时继续，在摘要和退出码中跟踪它们 |
| `./scripts/network_debug.sh` | 以 Pod 为中心的网络和 DNS 诊断 | `<pod-name>`（`<namespace>` 默认为 `default`） | `--strict`、`--insecure`、`K8S_REQUEST_TIMEOUT` 环境变量 | 分段报告到 stdout | 默认使用安全 API 探测；不安全的 TLS 需要显式的 `--insecure` |
| `./scripts/pod_diagnostics.py` | 深度 Pod 诊断（状态、描述、YAML、事件、每个容器的日志、节点上下文） | `<pod-name>` | `-n/--namespace`、`-o/--output` | 分段报告到 stdout 或文件 | 在缺少访问权限时快速失败；跳过可选的指标/日志块并显示清晰消息 |

### 脚本退出码

`./scripts/cluster_health.sh` 和 `./scripts/network_debug.sh` 共享相同的约定：

- `0`：检查完成且没有检查失败（除非设置了 `--strict`，否则允许警告）。
- `1`：一个或多个检查失败，或在 `--strict` 模式下出现警告。
- `2`：被阻塞的前置条件（例如：缺少 `kubectl`、没有活跃上下文、无法访问的命名空间/Pod）。

## 确定性调试工作流

针对任何 Kubernetes 问题遵循此系统化方法：

### 1. 预检和范围

```bash
kubectl config current-context
kubectl get ns
kubectl auth can-i get pods -n <namespace>
```

如果预检失败，先停止并修复访问/上下文问题。

### 2. 识别问题层级

对问题进行分类：
- **应用层**：应用崩溃、错误、bug
- **Pod 层**：Pod 无法启动、重启或 Pending
- **服务层**：网络连接、DNS 问题
- **节点层**：节点未就绪、资源耗尽
- **集群层**：控制平面问题、API 问题
- **存储层**：卷挂载失败、PVC 问题
- **配置层**：ConfigMap、Secret、RBAC 问题

### 3. 使用正确的脚本收集诊断信息

根据范围使用适当的诊断脚本：

#### Pod 级别诊断
使用 `./scripts/pod_diagnostics.py` 进行全面的 Pod 分析：

```bash
python3 ./scripts/pod_diagnostics.py <pod-name> -n <namespace>
```

此脚本收集：
- Pod 状态和描述
- Pod 事件
- 容器日志（当前和上一个）
- 资源使用
- 节点信息
- YAML 配置

输出可以保存用于分析：

```bash
python3 ./scripts/pod_diagnostics.py <pod-name> -n <namespace> -o diagnostics.txt
```

#### 集群级别健康检查
使用 `./scripts/cluster_health.sh` 进行整体集群诊断：

```bash
./scripts/cluster_health.sh > cluster-health-$(date +%Y%m%d-%H%M%S).txt
```

此脚本检查：
- 集群信息和版本
- 节点状态和资源
- 所有命名空间的 Pod
- 失败/Pending 的 Pod
- 最近事件
- Deployments、services、statefulsets、daemonsets
- PVC 和 PV
- 组件健康
- 常见错误状态（CrashLoopBackOff、ImagePullBackOff）

#### 网络诊断
使用 `./scripts/network_debug.sh` 处理连接问题：

```bash
./scripts/network_debug.sh <namespace> <pod-name>
# 或仅在显式需要时强制警告敏感度/不安全 TLS：
./scripts/network_debug.sh --strict <namespace> <pod-name>
./scripts/network_debug.sh --insecure <namespace> <pod-name>
```

此脚本分析：
- Pod 网络配置
- DNS 设置和解析
- 服务端点
- 网络策略
- 连接测试
- CoreDNS 日志

### 4. 遵循特定问题的参考工作流

根据识别到的问题，查阅 `./references/troubleshooting_workflow.md`：

- **Pod Pending**：资源/调度工作流
- **CrashLoopBackOff**：应用崩溃工作流
- **ImagePullBackOff**：镜像拉取工作流
- **服务问题**：网络连接工作流
- **DNS 故障**：DNS 故障排除工作流
- **资源耗尽**：性能调查工作流
- **存储问题**：PVC 绑定工作流
- **Deployment 卡住**：滚动更新工作流

### 5. 应用针对性修复

参考 `./references/common_issues.md` 获取特定症状的修复方法。

### 6. 验证并关闭

运行最终验证：

```bash
kubectl get pods -n <namespace> -o wide
kubectl get events -n <namespace> --sort-by='.lastTimestamp' | tail -20
kubectl rollout status deployment/<name> -n <namespace>
```

当用户可见的行为健康且没有新的关键警告事件出现时，问题就算解决了。

## 示例流程

### 示例 1：`payments` 命名空间中的 CrashLoopBackOff

```bash
python3 ./scripts/pod_diagnostics.py payments-api-7c97f95dfb-q9l7k -n payments -o payments-diagnostics.txt
kubectl logs payments-api-7c97f95dfb-q9l7k -n payments --previous --tail=100
kubectl get deploy payments-api -n payments -o yaml | grep -A 8 livenessProbe
```

然后打开 `./references/common_issues.md` 并应用 `CrashLoopBackOff` 解决方案。

### 示例 2：服务 DNS/连接故障

```bash
./scripts/network_debug.sh checkout checkout-api-75f49c9d8f-z6qtm
kubectl get svc checkout-api -n checkout
kubectl get endpoints checkout-api -n checkout
kubectl get networkpolicies -n checkout
```

然后遵循 `./references/troubleshooting_workflow.md` 中的 `服务连接工作流`。

## 基本手动命令

### Pod 调试

```bash
# 查看 Pod 状态
kubectl get pods -n <namespace> -o wide

# 详细的 Pod 信息
kubectl describe pod <pod-name> -n <namespace>

# 查看日志
kubectl logs <pod-name> -n <namespace>
kubectl logs <pod-name> -n <namespace> --previous  # 上一个容器
kubectl logs <pod-name> -n <namespace> -c <container>  # 特定容器

# 在 Pod 中执行命令
kubectl exec <pod-name> -n <namespace> -it -- /bin/sh

# 获取 Pod YAML
kubectl get pod <pod-name> -n <namespace> -o yaml
```

### 服务和网络调试

```bash
# 检查服务
kubectl get svc -n <namespace>
kubectl describe svc <service-name> -n <namespace>

# 检查端点
kubectl get endpoints -n <namespace>

# 测试 DNS
kubectl exec <pod-name> -n <namespace> -- nslookup kubernetes.default

# 查看事件
kubectl get events -n <namespace> --sort-by='.lastTimestamp'
```

### 资源监控

```bash
# 节点资源
kubectl top nodes
kubectl describe nodes

# Pod 资源
kubectl top pods -n <namespace>
kubectl top pod <pod-name> -n <namespace> --containers
```

### 紧急操作

```bash
# 重启 deployment
kubectl rollout restart deployment/<name> -n <namespace>

# 回滚 deployment
kubectl rollout undo deployment/<name> -n <namespace>

# 强制删除卡住的 Pod
kubectl delete pod <pod-name> -n <namespace> --force --grace-period=0

# 排空节点（维护）
kubectl drain <node-name> --ignore-daemonsets --delete-emptydir-data

# 隔离节点（阻止调度）
kubectl cordon <node-name>
```

## 完成标准

当以下所有条件都为真时，故障排除会话才算完成：
- [ ] 集群上下文和命名空间已确认。
- [ ] 已捕获相关的诊断脚本输出。
- [ ] 根本原因已确定并与证据关联（事件/日志/配置/状态）。
- [ ] 任何破坏性操作之前都有快照和回滚计划。
- [ ] 修复验证命令显示健康状态。
- [ ] 使用的参考路径（`./references/troubleshooting_workflow.md` 或 `./references/common_issues.md`）已记录在笔记中。

## 相关工具

用于 Kubernetes 调试的有用附加工具：
- **kubectl-debug**：高级调试插件
- **stern**：多 Pod 日志跟踪
- **kubectx/kubens**：上下文和命名空间切换
- **k9s**：Kubernetes 终端 UI
- **lens**：Kubernetes 桌面 IDE
- **Prometheus/Grafana**：监控和告警
- **Jaeger/Zipkin**：分布式追踪
