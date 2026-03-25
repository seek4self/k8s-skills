---
name: k8s-status-monitor
description: 查看 Kubernetes 集群中指定服务（Pod/Deployment）的详细状态，包括资源占用、运行状态、负载情况、重启次数、事件记录等。
---

# Kubernetes 服务状态监控技能

## 概述

用于查看 Kubernetes 集群中指定服务（Pod、Deployment、StatefulSet、DaemonSet）的详细状态信息，帮助用户快速了解服务的资源占用、运行状态、负载情况、健康度等关键指标。

## 触发短语

当请求类似于以下内容时使用此技能：
- "查看 nginx Pod 的运行状态"
- "显示 my-app 服务的资源占用情况"
- "获取 default 命名空间中所有 Pod 的状态"
- "检查 deployment 的负载和重启次数"
- "显示某个服务的 CPU 和内存使用情况"
- "查看 Pod 的事件和日志摘要"
- "监控服务的健康状态"

## 前置条件

### 必需
- 已安装并配置 `kubectl`
- 活跃的集群上下文
- 对目标命名空间和资源的读取访问权限

快速预检：

```bash
kubectl config current-context
kubectl auth can-i get pods -n <namespace>
kubectl auth can-i get deployments -n <namespace>
kubectl auth can-i top pods -n <namespace>
```

### 可选但推荐
- `metrics-server` 已安装（用于获取 CPU/内存指标）
- `jq`，用于更精确的 JSON 解析

## 何时使用此技能

将此技能用于：
- 快速查看 Pod/服务的运行状态
- 监控资源使用情况（CPU、内存、存储）
- 检查服务健康度和重启次数
- 了解服务的负载分布
- 查看服务的事件摘要
- 获取服务配置的概览

## 脚本概述

| 脚本 | 用途 | 必需参数 | 可选参数 | 输出 |
| --- | --- | --- | --- | --- |
| `./scripts/pod_status.py` | 查看单个或多个 Pod 的详细状态 | `<pod-name>` 或 `--all` | `-n/--namespace`, `-o/--output`, `--metrics` | 结构化状态报告 |
| `./scripts/deployment_status.py` | 查看 Deployment 的详细状态 | `<deployment-name>` 或 `--all` | `-n/--namespace`, `-o/--output` | 部署状态报告 |
| `./scripts/service_status.py` | 查看 Service 及其后端 Pod 的状态 | `<service-name>` 或 `--all` | `-n/--namespace`, `-o/--output` | 服务端点状态 |
| `./scripts/namespace_overview.py` | 获取命名空间整体概览 | `<namespace>` | `-o/--output`, `--metrics` | 命名空间资源概览 |

### 脚本退出码

- `0`：成功获取所有状态信息
- `1`：部分信息获取失败（如 metrics-server 不可用）
- `2`：前置条件失败（如缺少 kubectl、无访问权限）

## 使用工作流

### 1. 预检和范围

```bash
kubectl config current-context
kubectl get ns
kubectl auth can-i get pods -n <namespace>
```

### 2. 查看 Pod 状态

**查看单个 Pod：**
```bash
python3 ./scripts/pod_status.py <pod-name> -n <namespace>
```

**查看所有 Pod（带资源指标）：**
```bash
python3 ./scripts/pod_status.py --all -n <namespace> --metrics
```

**保存输出到文件：**
```bash
python3 ./scripts/pod_status.py <pod-name> -n <namespace> -o status.txt
```

### 3. 查看 Deployment 状态

```bash
python3 ./scripts/deployment_status.py <deployment-name> -n <namespace>
```

### 4. 查看 Service 状态

```bash
python3 ./scripts/service_status.py <service-name> -n <namespace>
```

### 5. 获取命名空间整体概览

```bash
python3 ./scripts/namespace_overview.py <namespace>
```

## 状态信息说明

### Pod 状态报告包含：

| 字段 | 说明 |
| --- | --- |
| 基本信息 | 名称、命名空间、节点、Pod IP |
| 容器状态 | 每个容器的运行状态、重启次数、退出码 |
| 资源使用 | CPU、内存使用量和限制（需要 metrics-server）|
| 条件 | Ready、Initialized、ContainersReady、PodScheduled |
| 事件摘要 | 最近的重要事件 |
| 启动时间 | Pod 创建时间和运行时长 |

### Deployment 状态报告包含：

| 字段 | 说明 |
| --- | --- |
| 副本状态 | 期望/可用/不可用的副本数 |
| 滚动更新 | 更新策略、进度 |
| 资源使用 | 总体 CPU/内存请求和限制 |
| Pod 分布 | Pod 在不同节点的分布情况 |
| 条件 | Available、Progressing |

### Service 状态报告包含：

| 字段 | 说明 |
| --- | --- |
| 端点信息 | Cluster IP、端口、类型 |
| 后端 Pod | 关联的 Pod 列表及状态 |
| 端点数量 | 就绪和总端点数 |
| 流量分布 | Pod 的流量分配情况 |

## 示例流程

### 示例 1：查看特定 Pod 的详细状态

```bash
python3 ./scripts/pod_status.py nginx-7c97f95dfb-q9l7k -n default --metrics
```

输出示例：
```
=== Pod 状态报告 ===
名称: nginx-7c97f95dfb-q9l7k
命名空间: default
节点: worker-01
Pod IP: 10.244.1.15
状态: Running

=== 容器状态 ===
名称: nginx
镜像: nginx:1.21
状态: Running
重启次数: 0

=== 资源使用 ===
CPU: 45m / 500m (9%)
内存: 128Mi / 512Mi (25%)

=== 事件摘要 ===
Normal  Scheduled  2h ago  Successfully assigned to worker-01
Normal  Pulled     2h ago  Container image already present
Normal  Created    2h ago  Created container nginx
Normal  Started    2h ago  Started container nginx
```

### 示例 2：查看 Deployment 状态

```bash
python3 ./scripts/deployment_status.py api-server -n production
```

### 示例 3：获取命名空间概览

```bash
python3 ./scripts/namespace_overview.py production --metrics
```

## 基本手动命令

### Pod 状态查询

```bash
# 基本状态
kubectl get pods -n <namespace> -o wide

# 带资源使用（需要 metrics-server）
kubectl top pods -n <namespace>

# 详细描述
kubectl describe pod <pod-name> -n <namespace>

# 查看事件
kubectl get events -n <namespace> --field-selector involvedObject.name=<pod-name>

# JSON 格式输出
kubectl get pod <pod-name> -n <namespace> -o json
```

### Deployment 状态查询

```bash
# 基本状态
kubectl get deployments -n <namespace>

# 详细描述
kubectl describe deployment <deployment-name> -n <namespace>

# 查看 Pod 标签
kubectl get pods -n <namespace> -l app=<app-label>

# 查看 rollout 状态
kubectl rollout status deployment/<deployment-name> -n <namespace>
```

### Service 状态查询

```bash
# 基本状态
kubectl get services -n <namespace>

# 查看端点
kubectl get endpoints <service-name> -n <namespace>

# 详细描述
kubectl describe service <service-name> -n <namespace>
```

### 节点状态查询

```bash
# 节点资源
kubectl top nodes
kubectl describe nodes

# 节点上的 Pod
kubectl get pods --all-namespaces --field-selector spec.nodeName=<node-name>
```

## 完成标准

当以下所有信息都已获取并展示给用户时，任务完成：
- [ ] 目标服务的当前状态
- [ ] 资源使用情况（CPU/内存，如果可用）
- [ ] 容器状态和重启次数
- [ ] 相关事件摘要
- [ ] 健康/就绪状态

## 相关工具

- **kubectl**：核心命令行工具
- **metrics-server**：集群资源指标收集
- **k9s**：Kubernetes 终端 UI
- **lens**：Kubernetes 桌面 IDE
- **kubectx/kubens**：上下文和命名空间切换

## 参考文档

- `./references/status_fields.md` - Pod 和容器状态字段详解
- `./references/resource_metrics.md` - 资源指标说明
- `./examples/sample_outputs.md` - 示例输出
