# Kubernetes 故障排除工作流

## 如何使用此参考

一旦您知道大致的症状类别，使用此文件进行确定性的、逐步的诊断。

路由指南：

| 症状 | 跳转到 |
| --- | --- |
| Pod 未调度 | `Pod Pending 工作流` |
| Pod 反复重启 | `Pod CrashLoopBackOff 工作流` |
| 镜像拉取失败 | `Pod ImagePullBackOff 工作流` |
| 服务或 DNS 失败 | `网络故障排除工作流` |
| 节点或 Pod 资源压力 | `资源和性能工作流` |
| PVC/PV/存储类问题 | `存储故障排除工作流` |
| 滚动更新被阻止 | `部署和滚动更新工作流` |

安全说明：
- 将 `kubectl delete ... --force`、`kubectl drain`、`kubectl rollout restart` 和 `kubectl rollout undo` 视为破坏性命令。
- 在运行破坏性操作之前捕获当前状态。

## 常规调试工作流

面对任何 Kubernetes 问题时，遵循此系统化方法：

### 1. 识别问题层

Kubernetes 问题通常分为以下几类：

```
应用层     → 应用程序崩溃、错误、bug
Pod 层     → Pod 无法启动、重启、Pending
服务层     → 网络连接、DNS 问题
节点层     → 节点未就绪、资源耗尽
集群层     → 控制平面问题、API 问题
存储层     → 卷挂载失败、PVC 问题
配置层     → ConfigMap、Secret、RBAC 问题
```

### 2. 收集初始信息

```bash
# 当前状态是什么？
kubectl get pods -n <namespace>
kubectl get events -n <namespace> --sort-by='.lastTimestamp'

# 快速状态检查
kubectl describe pod <pod-name> -n <namespace>
```

### 3. 基于状态深入排查

根据 Pod 状态遵循适当的工作流：

- **Pending** → 资源/调度工作流
- **ImagePullBackOff** → 镜像拉取工作流
- **CrashLoopBackOff** → 应用崩溃工作流
- **运行但不工作** → 服务/网络工作流
- **错误/未知** → 节点/集群工作流

---

## Pod 生命周期故障排除

### Pod Pending 工作流

```
1. kubectl describe pod → 检查事件部分
   ↓
2. 检查调度问题：
   - 资源不足？ → kubectl top nodes
   - 节点选择器问题？ → 检查 pod 配置中的 nodeSelector
   - 污点/容忍？ → kubectl get nodes -o custom-columns=NAME:.metadata.name,TAINTS:.spec.taints
   - PVC pending？ → kubectl get pvc -n <namespace>
   ↓
3. 采取行动：
   - 添加节点或释放资源
   - 调整节点选择器
   - 添加容忍
   - 修复 PVC/PV 绑定
```

### Pod CrashLoopBackOff 工作流

```
1. kubectl logs <pod> --previous
   ↓
2. 分析崩溃原因：
   - 应用错误？ → 修复代码/配置
   - 缺少依赖？ → 检查环境变量、卷、密钥
   - 资源限制？ → kubectl describe pod → 检查 OOMKilled
   - 健康检查失败？ → 检查存活/就绪探针设置
   ↓
3. 常见检查：
   kubectl get pod <pod> -o yaml | grep -A 10 env
   kubectl get pod <pod> -o yaml | grep -A 10 volumeMounts
   kubectl get pod <pod> -o yaml | grep -A 10 livenessProbe
   ↓
4. 修复并验证：
   - 更新 deployment/pod 配置
   - kubectl apply -f updated-config.yaml
   - 观察：kubectl get pods -w
```

### Pod ImagePullBackOff 工作流

```
1. kubectl describe pod → 找到确切的错误
   ↓
2. 验证镜像：
   - 镜像是否存在？ → docker pull <image>（本地测试）
   - 标签正确？ → 检查 deployment 配置
   - 私有仓库？ → 检查 imagePullSecrets
   ↓
3. 修复认证（如果需要）：
   kubectl create secret docker-registry <secret> \
     --docker-server=<server> \
     --docker-username=<user> \
     --docker-password=<pass>
   ↓
4. 使用 imagePullSecrets 更新 pod 配置
   ↓
5. 验证：
   kubectl get pods -w
```

---

## 网络故障排除工作流

### 服务连接工作流

```
1. 验证服务存在：
   kubectl get svc <service-name> -n <namespace>
   ↓
2. 检查端点：
   kubectl get endpoints <service-name> -n <namespace>
   ↓
   没有端点？ → 检查选择器是否匹配 pod 标签
   ↓
3. 测试 DNS 解析：
   kubectl run tmp-shell --rm -i --tty --image nicolaka/netshoot -- /bin/bash
   nslookup <service-name>.<namespace>.svc.cluster.local
   ↓
   DNS 失败？ → 检查 CoreDNS pod 和日志
   ↓
4. 测试连接：
   curl <service-name>.<namespace>.svc.cluster.local:<port>
   ↓
   连接失败？ → 检查：
   - 网络策略：kubectl get networkpolicies -n <namespace>
   - 目标端口与 pod 端口匹配
   - Pod 已就绪：kubectl get pods -n <namespace>
   ↓
5. 从集群外部检查（如果适用）：
   - LoadBalancer 服务？ → 检查外部 IP 是否已分配
   - Ingress？ → kubectl get ingress -n <namespace>
   - NodePort？ → 通过 <node-ip>:<nodePort> 访问
```

### DNS 问题工作流

```
1. 从问题 pod 测试 DNS：
   kubectl exec <pod> -n <namespace> -- nslookup kubernetes.default
   ↓
2. 检查 CoreDNS 健康：
   kubectl get pods -n kube-system -l k8s-app=kube-dns
   kubectl logs -n kube-system -l k8s-app=kube-dns
   ↓
3. 验证 DNS 服务：
   kubectl get svc -n kube-system kube-dns
   kubectl get endpoints -n kube-system kube-dns
   ↓
4. 检查 pod DNS 配置：
   kubectl exec <pod> -n <namespace> -- cat /etc/resolv.conf
   ↓
5. 如果需要，修复：
   - 重启 CoreDNS：kubectl rollout restart -n kube-system deployment/coredns
   - 检查网络策略允许 DNS（端口 53）
   - 验证 kubelet 配置
```

---

## 资源和性能工作流

### 高资源使用调查

```
1. 识别资源占用者：
   kubectl top nodes
   kubectl top pods --all-namespaces
   ↓
2. 检查特定 pod：
   kubectl top pod <pod-name> -n <namespace> --containers
   kubectl describe pod <pod-name> -n <namespace> | grep -A 10 "Limits"
   ↓
3. 分析应用程序：
   - 内存泄漏？ → 检查日志中的错误
   - CPU 峰值？ → 分析应用程序
   - 检查资源请求/限制是否合适？
   ↓
4. 采取行动：
   - 如果合法使用，增加限制
   - 如果是 bug/泄漏，修复应用程序
   - 如果需要扩展，实施 HPA
   - 添加资源配额以防止过度消耗
```

### 节点资源耗尽工作流

```
1. 检查节点状态：
   kubectl get nodes
   kubectl describe node <node-name>
   ↓
2. 查找压力条件：
   - MemoryPressure
   - DiskPressure
   - PIDPressure
   ↓
3. 检查节点资源：
   kubectl top node <node-name>
   ↓
4. 查找资源消费者：
   kubectl describe node <node-name> | grep -A 20 "Allocated resources"
   ↓
5. 操作：
   - 驱逐非关键 pod
   - 添加更多节点
   - 调整资源请求/限制
   - 如果是 DiskPressure，清理磁盘空间
```

---

## 存储故障排除工作流

### PVC 绑定问题工作流

```
1. 检查 PVC 状态：
   kubectl get pvc -n <namespace>
   kubectl describe pvc <pvc-name> -n <namespace>
   ↓
2. 检查匹配的 PV：
   kubectl get pv
   ↓
   没有匹配的 PV？ → 检查：
   - 存储类存在：kubectl get storageclass
   - 动态配置器工作正常
   - 需要手动 PV？
   ↓
3. 验证存储类：
   kubectl describe storageclass <class-name>
   ↓
4. 检查配置器日志（如果是动态的）：
   kubectl logs -n kube-system <provisioner-pod>
   ↓
5. 修复：
   - 创建匹配的 PV（静态）
   - 修复存储类配置（动态）
   - 验证配置器正在运行
```

---

## 部署和滚动更新工作流

### 卡住的部署工作流

```
1. 检查滚动更新状态：
   kubectl rollout status deployment/<name> -n <namespace>
   ↓
2. 检查副本集：
   kubectl get rs -n <namespace>
   kubectl describe rs <new-replicaset> -n <namespace>
   ↓
3. 检查新 pod 状态：
   kubectl get pods -n <namespace> -l app=<app-label>
   ↓
   Pod 失败？ → 遵循 pod 故障排除工作流
   ↓
4. 检查滚动更新策略：
   kubectl get deployment <name> -n <namespace> -o yaml | grep -A 10 strategy
   ↓
5. 选项：
   - 修复 pod 问题，滚动更新将继续
   - 暂停滚动更新：kubectl rollout pause deployment/<name>
   - 回滚：kubectl rollout undo deployment/<name>
   - 检查修订历史：kubectl rollout history deployment/<name>
```

---

## 快速参考命令

### 基本调试命令

```bash
# Pod 调试
kubectl get pods -n <namespace> -o wide
kubectl describe pod <pod> -n <namespace>
kubectl logs <pod> -n <namespace> [-c container]
kubectl logs <pod> -n <namespace> --previous
kubectl exec <pod> -n <namespace> -it -- /bin/sh

# 服务调试
kubectl get svc -n <namespace>
kubectl get endpoints -n <namespace>
kubectl describe svc <service> -n <namespace>

# 事件
kubectl get events -n <namespace> --sort-by='.lastTimestamp'

# 资源使用
kubectl top nodes
kubectl top pods -n <namespace>

# 网络调试
kubectl run tmp-shell --rm -i --tty --image nicolaka/netshoot -- /bin/bash

# 集群健康
kubectl get nodes
kubectl cluster-info
kubectl get componentstatuses
```

### 紧急命令

```bash
# 删除卡住的 pod
kubectl delete pod <pod> -n <namespace> --force --grace-period=0

# 重启部署
kubectl rollout restart deployment/<name> -n <namespace>

# 回滚部署
kubectl rollout undo deployment/<name> -n <namespace>

# 隔离节点（阻止新 pod）
kubectl cordon <node-name>

# 排空节点（驱逐 pod）
kubectl drain <node-name> --ignore-daemonsets --delete-emptydir-data
```

## 工作流完成标准

当所有检查通过时，故障排除运行完成：
- [ ] 问题类别已映射到上述工作流之一。
- [ ] 已捕获证据（事件、日志、describe 输出和至少一个配置/状态快照）。
- [ ] 根本原因和修复通过可观察数据连接。
- [ ] 修复后验证成功（`kubectl get`、`kubectl rollout status` 或服务连接检查）。
- [ ] 任何破坏性操作都已记录原因和回滚选项。
