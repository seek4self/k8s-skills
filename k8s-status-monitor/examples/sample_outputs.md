# 示例输出

本文档展示 `k8s-status-monitor` 技能的典型输出示例。

## Pod 状态示例

### 健康的 Pod

```
============================================================
=== Pod 状态报告 ===
============================================================
名称: nginx-7c97f95dfb-q9l7k
命名空间: default
节点: worker-01
Pod IP: 10.244.1.15
状态: Running
运行时长: 2h30m

--- 条件 ---
  ✓ Initialized
  ✓ Ready
  ✓ ContainersReady
  ✓ PodScheduled

--- 容器状态 ---
  名称: nginx
  状态: Running (2h30m)
  重启次数: 0
  CPU: 45m
  内存: 128Mi

--- 资源配置 ---
  nginx:
    CPU 请求/限制: 100m / 500m
    内存 请求/限制: 128Mi / 512Mi

--- 最近事件 ---
  ℹ️ [Scheduled] 2h ago - Successfully assigned to worker-01
  ℹ️ [Pulled] 2h ago - Container image already present
  ℹ️ [Created] 2h ago - Created container nginx
  ℹ️ [Started] 2h ago - Started container nginx
============================================================
```

### CrashLoopBackOff 的 Pod

```
============================================================
=== Pod 状态报告 ===
============================================================
名称: api-server-5d4f8b9c7-x2k9m
命名空间: production
节点: worker-02
Pod IP: 10.244.2.45
状态: Running
运行时长: 5m

--- 条件 ---
  ✓ Initialized
  ✗ Ready
  ✗ ContainersReady
  ✓ PodScheduled

--- 容器状态 ---
  名称: api
  状态: Waiting: CrashLoopBackOff
  重启次数: 5

--- 资源配置 ---
  api:
    CPU 请求/限制: 200m / 1000m
    内存 请求/限制: 256Mi / 512Mi

--- 最近事件 ---
  ℹ️ [Scheduled] 5m ago - Successfully assigned to worker-02
  ℹ️ [Pulled] 5m ago - Container image "api:v1.2.3" already present
  ℹ️ [Created] 5m ago - Created container api
  ℹ️ [Started] 5m ago - Started container api
  ⚠️ [BackOff] 1m ago - Back-off restarting failed container
============================================================
```

### 内存不足的 Pod

```
============================================================
=== Pod 状态报告 ===
============================================================
名称: data-processor-8f7d6e5c4-b3n2k
命名空间: data
节点: worker-03
Pod IP: 10.244.3.78
状态: Running
运行时长: 15m

--- 条件 ---
  ✓ Initialized
  ✗ Ready
  ✗ ContainersReady
  ✓ PodScheduled

--- 容器状态 ---
  名称: processor
  状态: Terminated: OOMKilled (Exit Code: 137)
  重启次数: 3
  CPU: 850m
  内存: 512Mi (已达限制)

--- 资源配置 ---
  processor:
    CPU 请求/限制: 500m / 1000m
    内存 请求/限制: 256Mi / 512Mi

--- 最近事件 ---
  ℹ️ [Scheduled] 15m ago - Successfully assigned to worker-03
  ℹ️ [Pulled] 15m ago - Container image pulled
  ℹ️ [Created] 15m ago - Created container processor
  ℹ️ [Started] 15m ago - Started container processor
  ⚠️ [OOMKilling] 3m ago - Memory cgroup out of memory
============================================================
```

## Deployment 状态示例

```
============================================================
=== Deployment 状态报告 ===
============================================================
名称: api-server
命名空间: production

--- 副本状态 ---
期望副本数: 3
当前副本数: 3
就绪副本数: 3
可用副本数: 3
已更新副本数: 3
健康度: ✓ 100.0%

--- 更新策略 ---
策略类型: RollingUpdate
最大激增: 25%
最大不可用: 25%

--- 条件 ---
  ✓ Available
    原因: MinimumReplicasAvailable
    信息: Deployment has minimum availability.
  ✓ Progressing
    原因: NewReplicaSetAvailable
    信息: ReplicaSet "api-server-7c97f95dfb" has successfully progressed.

--- 容器资源配置 ---
  api:
    镜像: api:v2.1.0
    CPU: 200m / 1000m (请求/限制)
    内存: 256Mi / 512Mi (请求/限制)

--- Pod 分布 (3 个 Pod) ---
  worker-01: 1 个 Pod
  worker-02: 1 个 Pod
  worker-03: 1 个 Pod

--- Pod 状态摘要 ---
  api-server-7c97f95dfb-a1b2c: Running (IP: 10.244.1.23)
  api-server-7c97f95dfb-d4e5f: Running (IP: 10.244.2.45)
  api-server-7c97f95dfb-g6h7i: Running (IP: 10.244.3.67)

--- ReplicaSet 历史 ---
  api-server-7c97f95dfb: 3/3 就绪 (当前)
  api-server-5d4f8b9c7: 0/0 就绪
============================================================
```

## Service 状态示例

```
============================================================
=== Service 状态报告 ===
============================================================
名称: api-service
命名空间: production

--- 基本信息 ---
类型: ClusterIP
Cluster IP: 10.96.123.45

--- 端口配置 (2 个端口) ---
  http: 80 → 8080/TCP
  https: 443 → 8443/TCP

--- 标签选择器 ---
  app: api-server
  version: v2

--- 端点状态 ---
就绪端点: 3
未就绪端点: 0
总端点: 3

端点列表:
  ✓ 10.244.1.23 (api-server-7c97f95dfb-a1b2c)
  ✓ 10.244.2.45 (api-server-7c97f95dfb-d4e5f)
  ✓ 10.244.3.67 (api-server-7c97f95dfb-g6h7i)

--- 后端 Pod (3 个) ---
就绪 Pod: 3/3
  ✓ api-server-7c97f95dfb-a1b2c: Running (IP: 10.244.1.23)
  ✓ api-server-7c97f95dfb-d4e5f: Running (IP: 10.244.2.45)
  ✓ api-server-7c97f95dfb-g6h7i: Running (IP: 10.244.3.67)
============================================================
```

## 命名空间概览示例

```
============================================================
=== 命名空间概览: production ===
============================================================

--- 基本信息 ---
状态: Active
创建时间: 2024-01-15T08:30:00Z
标签: 3 个
  name: production
  environment: prod
  team: platform

--- 资源统计 ---
Pods: 25
Services: 8
Deployments: 10

--- Pod 状态分布 ---
  ✓ Running: 22
  ⚠️ Pending: 2
  ✗ Failed: 1

就绪状态: 22/25 (88.0%)

--- Pod 节点分布 ---
  worker-01: 10 个 Pod
  worker-02: 8 个 Pod
  worker-03: 7 个 Pod

--- 资源使用 (Top 10 CPU) ---
  data-processor-8f7d6e5c4-b3n2k: CPU 850m, 内存 512Mi
  analytics-worker-3a2b1c0d9-x8y7z: CPU 620m, 内存 1Gi
  cache-server-9f8e7d6c5-a4b3c: CPU 450m, 内存 256Mi
  api-server-7c97f95dfb-a1b2c: CPU 200m, 内存 256Mi
  api-server-7c97f95dfb-d4e5f: CPU 195m, 内存 254Mi
  api-server-7c97f95dfb-g6h7i: CPU 190m, 内存 252Mi
  web-frontend-5d4f8b9c7-p1q2r: CPU 120m, 内存 128Mi
  web-frontend-5d4f8b9c7-s3t4u: CPU 115m, 内存 126Mi
  worker-queue-2c3d4e5f6-v7w8x: CPU 80m, 内存 64Mi
  logging-agent-a1b2c3d4e-f5g6h: CPU 50m, 内存 128Mi

--- Deployment 状态 (10 个) ---
  ✓ api-server: 3/3 就绪
  ✓ web-frontend: 2/2 就绪
  ✓ cache-server: 1/1 就绪
  ✓ logging-agent: 3/3 就绪
  ⚠️ data-processor: 2/3 就绪
  ✓ worker-queue: 2/2 就绪
  ✓ analytics-worker: 1/1 就绪
  ✓ notification-service: 2/2 就绪
  ✓ auth-service: 2/2 就绪
  ✗ batch-processor: 0/1 就绪

总计: 18/20 副本就绪

--- Service 列表 (8 个) ---
  api-service: ClusterIP (10.96.123.45) 端口: 80, 443
  web-frontend: ClusterIP (10.96.123.46) 端口: 80
  cache-service: ClusterIP (10.96.123.47) 端口: 6379
  auth-service: ClusterIP (10.96.123.48) 端口: 8080
  notification-svc: ClusterIP (10.96.123.49) 端口: 5000
  metrics-svc: ClusterIP (10.96.123.50) 端口: 9090
  logging-svc: ClusterIP (10.96.123.51) 端口: 9200
  external-api: LoadBalancer (10.96.123.52) 端口: 443
    LoadBalancer 入口:
      IP: 203.0.113.10

--- 资源配额 (1 个) ---
  compute-quota:
    requests.cpu: 3500m / 4000m
    requests.memory: 6Gi / 8Gi
    limits.cpu: 8000m / 10000m
    limits.memory: 16Gi / 20Gi
============================================================

概览完成。命名空间 production 包含:
  - Pods: 25
  - Services: 8
  - Deployments: 10
```

## 批量查看示例

### 查看所有 Pod

```bash
$ python3 scripts/pod_status.py --all -n production --metrics

正在查看 production 命名空间中的所有 Pod (25 个)...

[1/25] api-server-7c97f95dfb-a1b2c - Running
[2/25] api-server-7c97f95dfb-d4e5f - Running
[3/25] api-server-7c97f95dfb-g6h7i - Running
...

============================================================
汇总:
总计 Pod: 25
Running: 22
Pending: 2
Failed: 1

就绪 Pod: 22/25 (88%)
============================================================
```

### 查看所有 Deployment

```bash
$ python3 scripts/deployment_status.py --all -n production

正在查看 production 命名空间中的所有 Deployment (10 个)...

============================================================
快速概览:
名称                    就绪    健康度
----                    ----    ------
api-server              3/3     ✓
web-frontend            2/2     ✓
cache-server            1/1     ✓
data-processor          2/3     ⚠️
batch-processor         0/1     ✗
...
============================================================
```
