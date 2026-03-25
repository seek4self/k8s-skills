# Kubernetes 状态字段详解

本文档详细说明 Kubernetes Pod 和容器状态的各种字段含义。

## Pod 状态 (Phase)

| 状态 | 含义 | 说明 |
|------|------|------|
| **Pending** | 挂起 | Pod 已被 Kubernetes 接受，但有一个或多个容器尚未创建。可能原因：镜像拉取中、调度中、存储挂载中 |
| **Running** | 运行中 | Pod 已绑定到节点，所有容器已创建，至少有一个容器正在运行 |
| **Succeeded** | 成功 | 所有容器成功终止，不会重启（适用于 Job/CronJob） |
| **Failed** | 失败 | 所有容器已终止，至少有一个容器以失败状态退出 |
| **Unknown** | 未知 | 无法获取 Pod 状态，通常是与节点通信失败 |

## Pod 条件 (Conditions)

Pod 有一组条件描述其状态：

| 条件类型 | 状态 | 含义 |
|----------|------|------|
| **PodScheduled** | True | Pod 已成功调度到节点 |
| **PodScheduled** | False | Pod 尚未被调度（可能是资源不足、亲和性规则等） |
| **ContainersReady** | True | 所有容器都已就绪 |
| **ContainersReady** | False | 一个或多个容器未就绪 |
| **Initialized** | True | 所有初始化容器已成功完成 |
| **Initialized** | False | 初始化容器尚未完成或失败 |
| **Ready** | True | Pod 可以接收请求，通过了就绪探针检查 |
| **Ready** | False | Pod 未准备好接收请求 |

## 容器状态

### 等待状态 (Waiting)

| 原因 | 说明 |
|------|------|
| **ContainerCreating** | 容器正在创建中 |
| **CrashLoopBackOff** | 容器反复崩溃，Kubernetes 正在 backoff 重试 |
| **ErrImagePull** | 拉取镜像失败 |
| **ImagePullBackOff** | 镜像拉取失败，正在 backoff 重试 |
| **CreateContainerConfigError** | 无法创建容器配置 |
| **CreateContainerError** | 创建容器失败 |
| **InvalidImageName** | 镜像名称无效 |

### 终止状态 (Terminated)

| 退出码 | 含义 |
|--------|------|
| **0** | 正常退出 |
| **1** | 应用程序错误 |
| **137** | 被 SIGKILL 终止（通常是 OOMKill 或手动终止） |
| **143** | 被 SIGTERM 终止 |
| **255** | 退出状态未知 |

## OOMKill (内存不足杀死)

当容器被 OOMKill 时：

1. Exit Code: 137
2. Reason: OOMKilled
3. 在 `kubectl describe pod` 输出中可以看到：
   ```
   Last State: Terminated
     Reason:    OOMKilled
     Exit Code: 137
   ```

**解决方法：**
- 增加容器的内存限制
- 优化应用程序内存使用
- 检查内存泄漏

## 资源指标

### CPU 单位

| 单位 | 说明 | 示例 |
|------|------|------|
| **m** | 毫核（millicores） | 500m = 0.5 CPU |
| **无单位** | 完整 CPU 核心数 | 1 = 1 个 CPU 核心 |

### 内存单位

| 单位 | 说明 | 等效值 |
|------|------|--------|
| **Ki** | 千字节（Kibibytes） | 1024 字节 |
| **Mi** | 兆字节（Mebibytes） | 1024 Ki |
| **Gi** | 吉字节（Gibibytes） | 1024 Mi |
| **K/M/G** | 十进制单位 | 1000 字节 |

## 健康检查类型

### 存活探针 (Liveness Probe)

- **目的**：检测容器是否正常运行
- **失败动作**：Kubernetes 会重启容器
- **适用场景**：检测死锁、无限循环等应用故障

### 就绪探针 (Readiness Probe)

- **目的**：检测容器是否准备好接收请求
- **失败动作**：Pod 从 Service 端点中移除
- **适用场景**：应用启动时加载数据、依赖服务未就绪

### 启动探针 (Startup Probe)

- **目的**：检测容器应用是否已启动
- **成功前**：禁用存活和就绪探针
- **适用场景**：启动时间较长的应用

## 重启策略

| 策略 | 说明 |
|------|------|
| **Always** | 无论退出码如何，总是重启容器（默认） |
| **OnFailure** | 仅在容器以非零状态码退出时重启 |
| **Never** | 从不重启容器 |

## 常见状态组合

| Pod Phase | 条件 | 含义 |
|-----------|------|------|
| Pending | PodScheduled=False | 调度问题 |
| Pending | Initialized=False | 初始化容器问题 |
| Running | Ready=False | 就绪探针失败 |
| Running | ContainersReady=False | 容器未就绪 |
| Failed | - | 应用崩溃或配置错误 |

## 故障排除流程

1. **检查 Pod Phase**
   ```bash
   kubectl get pod <pod-name> -o jsonpath='{.status.phase}'
   ```

2. **检查 Pod 条件**
   ```bash
   kubectl get pod <pod-name> -o jsonpath='{.status.conditions}'
   ```

3. **检查容器状态**
   ```bash
   kubectl get pod <pod-name> -o jsonpath='{.status.containerStatuses}'
   ```

4. **查看事件**
   ```bash
   kubectl get events --field-selector involvedObject.name=<pod-name>
   ```

5. **查看日志**
   ```bash
   kubectl logs <pod-name>
   kubectl logs <pod-name> --previous
   ```
