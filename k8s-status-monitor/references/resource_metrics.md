# Kubernetes 资源指标说明

本文档说明 Kubernetes 中资源指标的含义、计算方式和监控方法。

## 资源类型

### 可压缩资源

#### CPU

- **特性**：可压缩资源，可以限制使用量
- **单位**：
  - `m`：毫核（millicores），1 CPU = 1000m
  - 无单位：完整 CPU 核心数
- **限制方式**：CPU 时间片限制

**示例：**
```yaml
resources:
  requests:
    cpu: "250m"      # 0.25 CPU
  limits:
    cpu: "500m"      # 0.5 CPU
```

### 不可压缩资源

#### 内存

- **特性**：不可压缩，超出限制会被 OOMKill
- **单位**：
  - `Ki`：Kibibytes（1024 字节）
  - `Mi`：Mebibytes（1024 Ki）
  - `Gi`：Gibibytes（1024 Mi）

**示例：**
```yaml
resources:
  requests:
    memory: "128Mi"  # 128 MB
  limits:
    memory: "256Mi"  # 256 MB
```

### 其他资源

| 资源 | 说明 |
|------|------|
| **ephemeral-storage** | 临时存储（容器层、日志、EmptyDir）|
| **hugepages-*"** | 大页内存 |
| **nvidia.com/gpu** | GPU 资源（需要设备插件）|

## 资源配额 (Quality of Service)

根据资源请求和限制的配置，Pod 被分为三类 QoS：

### Guaranteed（保证型）

**条件：**
- 每个容器都有 CPU 和内存的 requests 和 limits
- 对每个资源：requests == limits

**特点：**
- 最高优先级
- 不会被驱逐，除非超出限制

**示例：**
```yaml
resources:
  requests:
    cpu: "500m"
    memory: "256Mi"
  limits:
    cpu: "500m"
    memory: "256Mi"
```

### Burstable（突发型）

**条件：**
- 至少有一个容器有资源请求或限制
- 不满足 Guaranteed 的条件

**特点：**
- 中等优先级
- 可以使用超出请求的资源（直到限制）

**示例：**
```yaml
resources:
  requests:
    cpu: "250m"
    memory: "128Mi"
  limits:
    cpu: "500m"
    memory: "256Mi"
```

### BestEffort（尽力型）

**条件：**
- 没有任何容器的资源请求或限制

**特点：**
- 最低优先级
- 首先被驱逐
- 可以使用节点上所有可用资源

**示例：**
```yaml
# 没有 resources 字段
```

## 查看资源指标

### 使用 kubectl top

```bash
# 查看节点资源使用
kubectl top nodes

# 查看 Pod 资源使用
kubectl top pods

# 查看 Pod 容器级资源使用
kubectl top pods --containers

# 查看特定命名空间
kubectl top pods -n <namespace>

# 按 CPU 排序
kubectl top pods --sort-by=cpu

# 按内存排序
kubectl top pods --sort-by=memory
```

### 使用 Metrics API

```bash
# 直接访问 Metrics API
kubectl get --raw /apis/metrics.k8s.io/v1beta1/pods
kubectl get --raw /apis/metrics.k8s.io/v1beta1/nodes
```

## 理解 top 命令输出

### Pod Top 输出

```
NAME                     CPU(cores)   MEMORY(bytes)
nginx-7c97f95dfb-q9l7k   45m          128Mi
```

- **CPU(cores)**：当前 CPU 使用量（毫核）
- **MEMORY(bytes)**：当前内存使用量

### Node Top 输出

```
NAME        CPU(cores)   CPU%   MEMORY(bytes)   MEMORY%
worker-01   850m         42%    6144Mi          51%
```

- **CPU%**：相对于节点总 CPU 的使用百分比
- **MEMORY%**：相对于节点总内存的使用百分比

## 资源使用计算

### CPU 使用率计算

```
CPU 使用率 % = (当前使用量 / CPU 限制) × 100

示例：
- 当前使用：45m
- 限制：500m
- 使用率 = (45 / 500) × 100 = 9%
```

### 内存使用率计算

```
内存使用率 % = (当前使用量 / 内存限制) × 100

示例：
- 当前使用：128Mi
- 限制：512Mi
- 使用率 = (128 / 512) × 100 = 25%
```

## 资源监控最佳实践

### 1. 始终设置资源请求

```yaml
resources:
  requests:
    cpu: "100m"
    memory: "128Mi"
```

**好处：**
- 帮助调度器做出更好的决策
- 确保应用获得最低资源保障

### 2. 合理设置限制

```yaml
resources:
  limits:
    cpu: "1000m"
    memory: "512Mi"
```

**注意事项：**
- CPU 限制是可压缩的，不会导致 Pod 被杀死
- 内存限制是不可压缩的，超出会导致 OOMKill

### 3. 监控资源使用趋势

```bash
# 使用 watch 持续监控
watch -n 5 kubectl top pods

# 或者使用 Stern 持续监控日志和资源
stern <pod-name> --timestamps
```

### 4. 设置资源告警

使用 Prometheus 和 Alertmanager 设置告警规则：

```yaml
# CPU 使用率告警
groups:
- name: resource-alerts
  rules:
  - alert: HighCPUUsage
    expr: |
      (
        container_cpu_usage_seconds_total{container!=""}
        /
        container_spec_cpu_quota{container!=""} * 100
      ) > 80
    for: 5m
    annotations:
      summary: "High CPU usage detected"

  - alert: HighMemoryUsage
    expr: |
      (
        container_memory_working_set_bytes{container!=""}
        /
        container_spec_memory_limit_bytes{container!=""} * 100
      ) > 85
    for: 5m
    annotations:
      summary: "High memory usage detected"
```

## 资源不足故障排除

### CPU 不足

**症状：**
- 应用响应缓慢
- CPU 使用率接近 100%

**解决方案：**
- 增加 CPU 限制
- 优化应用性能
- 水平扩展（增加副本数）

### 内存不足

**症状：**
- Pod 被 OOMKill
- Exit Code 137

**解决方案：**
- 增加内存限制
- 检查内存泄漏
- 优化应用内存使用

### 存储不足

**症状：**
- Pod 处于 Evicted 状态
- 磁盘压力告警

**解决方案：**
- 清理日志和临时文件
- 增加节点存储
- 配置日志轮转

## 资源配额 (ResourceQuota)

限制命名空间的总资源使用：

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: compute-quota
  namespace: production
spec:
  hard:
    requests.cpu: "1000m"
    requests.memory: 1Gi
    limits.cpu: "2000m"
    limits.memory: 2Gi
    pods: "10"
```

## 限制范围 (LimitRange)

设置命名空间中资源的默认值和范围：

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: default-limits
  namespace: production
spec:
  limits:
  - default:
      cpu: "500m"
      memory: "256Mi"
    defaultRequest:
      cpu: "100m"
      memory: "128Mi"
    type: Container
```
