# 常见 Kubernetes 问题和故障排除

## 如何使用此参考

收集诊断信息后，使用此文件作为症状到修复的查找。

建议顺序：
1. 将观察到的症状与最接近的问题标题匹配。
2. 运行列出的 `调试步骤` 命令并确认可以重现故障。
3. 从 `解决方案` 中应用破坏性最小的修复。
4. 重新运行验证命令并确认症状已消失。

如果需要端到端决策流程而不是已知的症状查找，请使用 `./references/troubleshooting_workflow.md`。

## Pod 问题

### CrashLoopBackOff

**症状：**
- Pod 反复崩溃并重启
- 状态显示 `CrashLoopBackOff`
- 重启计数不断增加

**常见原因：**
1. 应用程序错误导致立即退出
2. 缺少环境变量或配置
3. 资源不足（内存/CPU）
4. 健康检查失败（存活探针）
5. 缺少依赖项或卷

**调试步骤：**
```bash
# 检查 Pod 事件
kubectl describe pod <pod-name> -n <namespace>

# 查看当前日志
kubectl logs <pod-name> -n <namespace>

# 查看上一个容器的日志（来自崩溃的容器）
kubectl logs <pod-name> -n <namespace> --previous

# 检查资源限制
kubectl get pod <pod-name> -n <namespace> -o yaml | grep -A 5 resources

# 检查存活/就绪探针
kubectl get pod <pod-name> -n <namespace> -o yaml | grep -A 10 livenessProbe
```

**解决方案：**
- 修复导致崩溃的应用程序代码
- 通过 ConfigMap/Secret 添加缺少的环境变量
- 增加资源限制
- 调整或删除过于激进的存活探针
- 确保所有必需的卷都已挂载且可访问

---

### ImagePullBackOff / ErrImagePull

**症状：**
- Pod 状态显示 `ImagePullBackOff` 或 `ErrImagePull`
- Pod 无法启动
- 事件显示镜像拉取错误

**常见原因：**
1. 镜像不存在或镜像名称/标签错误
2. 私有仓库需要认证
3. 访问仓库的网络问题
4. 镜像拉取密钥缺失或不正确
5. 仓库速率限制

**调试步骤：**
```bash
# 检查确切的错误消息
kubectl describe pod <pod-name> -n <namespace>

# 验证镜像名称和标签
kubectl get pod <pod-name> -n <namespace> -o yaml | grep image:

# 检查镜像拉取密钥
kubectl get pod <pod-name> -n <namespace> -o yaml | grep imagePullSecrets -A 2

# 列出命名空间中的密钥
kubectl get secrets -n <namespace>

# 在节点上手动测试镜像拉取
docker pull <image-name>
```

**解决方案：**
- 验证镜像存在于仓库中：`docker pull <image>`
- 创建镜像拉取密钥：`kubectl create secret docker-registry <secret-name> --docker-server=<registry> --docker-username=<user> --docker-password=<pass>`
- 将 imagePullSecrets 添加到 Pod 配置
- 使用正确的镜像标签（在生产中避免使用 `latest`）
- 检查仓库凭证和权限

---

### Pending 的 Pod

**症状：**
- Pod 卡在 `Pending` 状态
- Pod 从未被调度

**常见原因：**
1. 集群资源不足（CPU/内存）
2. 没有节点匹配 Pod 的节点选择器
3. 节点上的污点阻止调度
4. PersistentVolumeClaim 未绑定
5. Pod 亲和性/反亲和性规则无法满足

**调试步骤：**
```bash
# 检查调度事件
kubectl describe pod <pod-name> -n <namespace>

# 检查节点资源
kubectl top nodes
kubectl describe nodes

# 检查 PVC 状态
kubectl get pvc -n <namespace>

# 检查节点选择器和污点
kubectl get pod <pod-name> -n <namespace> -o yaml | grep -A 5 nodeSelector
kubectl get nodes -o custom-columns=NAME:.metadata.name,TAINTS:.spec.taints
```

**解决方案：**
- 向集群添加更多节点或释放资源
- 删除/调整节点选择器
- 为污点添加容忍
- 为 PVC 创建或修复 PersistentVolume
- 调整亲和性/反亲和性规则
- 检查资源配额：`kubectl get resourcequota -n <namespace>`

---

### OOMKilled（内存不足）

**症状：**
- Pod 以退出码 137 重启
- 最后状态显示 `OOMKilled`
- 容器因内存而被杀死

**调试步骤：**
```bash
# 检查 Pod 状态和最后状态
kubectl get pod <pod-name> -n <namespace> -o yaml | grep -A 10 lastState

# 检查内存限制
kubectl get pod <pod-name> -n <namespace> -o yaml | grep -A 5 resources

# 检查实际内存使用
kubectl top pod <pod-name> -n <namespace> --containers
```

**解决方案：**
- 增加内存限制
- 修复应用程序中的内存泄漏
- 优化应用程序内存使用
- 如果缺少，添加内存请求/限制

---

## 服务和网络问题

### 服务无法访问

**症状：**
- 无法从集群内部或外部连接到服务
- 连接超时或被拒绝

**常见原因：**
1. 服务选择器与 Pod 标签不匹配
2. 目标端口不匹配
3. 网络策略阻止流量
4. 服务类型不正确（ClusterIP vs LoadBalancer）
5. 端点未创建

**调试步骤：**
```bash
# 检查服务配置
kubectl get svc <service-name> -n <namespace> -o yaml

# 检查端点
kubectl get endpoints <service-name> -n <namespace>

# 检查 Pod 标签
kubectl get pods -n <namespace> --show-labels

# 从另一个 Pod 测试
kubectl run tmp-shell --rm -i --tty --image nicolaka/netshoot -- /bin/bash
# 在 Pod 内部：curl <service-name>.<namespace>.svc.cluster.local

# 检查网络策略
kubectl get networkpolicies -n <namespace>
```

**解决方案：**
- 确保服务选择器与 Pod 标签完全匹配
- 验证 port 和 targetPort 是否正确
- 检查网络策略允许流量
- 为用例使用正确的服务类型
- 确保 Pod 正在运行且就绪

---

### DNS 解析失败

**症状：**
- Pod 无法解析服务名称
- `nslookup` 或 `dig` 命令失败
- DNS 超时

**常见原因：**
1. CoreDNS 未正常运行
2. DNS 服务不可访问
3. Pod DNS 配置不正确
4. 网络策略阻止 DNS

**调试步骤：**
```bash
# 检查 CoreDNS Pod
kubectl get pods -n kube-system -l k8s-app=kube-dns

# 检查 CoreDNS 日志
kubectl logs -n kube-system -l k8s-app=kube-dns

# 从 Pod 测试 DNS
kubectl exec <pod-name> -n <namespace> -- nslookup kubernetes.default

# 检查 Pod DNS 配置
kubectl exec <pod-name> -n <namespace> -- cat /etc/resolv.conf

# 检查 DNS 服务
kubectl get svc -n kube-system kube-dns
```

**解决方案：**
- 重启 CoreDNS：`kubectl rollout restart deployment/coredns -n kube-system`
- 验证 DNS 服务端点存在
- 检查网络策略允许端口 53
- 验证 kubelet DNS 设置

---

## 卷和存储问题

### PersistentVolumeClaim Pending

**症状：**
- PVC 卡在 `Pending` 状态
- Pod 因卷挂载而无法启动

**调试步骤：**
```bash
# 检查 PVC 状态
kubectl describe pvc <pvc-name> -n <namespace>

# 列出可用的 PV
kubectl get pv

# 检查存储类
kubectl get storageclass
```

**解决方案：**
- 创建匹配的 PersistentVolume
- 验证存储类存在且正确
- 检查卷配置器是否正常工作
- 确保有足够的存储可用

---

## 资源和配置问题

### ConfigMap/Secret 未找到

**症状：**
- Pod 无法启动
- 事件显示卷挂载错误
- 缺少环境变量

**调试步骤：**
```bash
# 列出 ConfigMaps
kubectl get configmaps -n <namespace>

# 列出 Secrets
kubectl get secrets -n <namespace>

# 检查 Pod 配置
kubectl get pod <pod-name> -n <namespace> -o yaml | grep -A 10 env
```

**解决方案：**
- 创建缺失的 ConfigMap/Secret
- 验证名称完全匹配（区分大小写）
- 检查命名空间匹配
- 确保引用的键存在于 ConfigMap/Secret 中

---

## 性能问题

### 高 CPU/内存使用

**调试步骤：**
```bash
# 检查资源使用
kubectl top nodes
kubectl top pods -n <namespace>

# 检查资源请求/限制
kubectl describe pod <pod-name> -n <namespace> | grep -A 5 Limits

# 获取详细指标
kubectl get --raw /apis/metrics.k8s.io/v1beta1/namespaces/<namespace>/pods/<pod-name>
```

**解决方案：**
- 优化应用程序代码
- 调整资源请求/限制
- 使用更多副本水平扩展
- 实施缓存或性能改进

---

## 部署问题

### 部署卡住/未滚动更新

**症状：**
- 新版本未部署
- 旧 Pod 仍在运行
- 滚动更新卡住

**调试步骤：**
```bash
# 检查滚动更新状态
kubectl rollout status deployment/<deployment-name> -n <namespace>

# 检查滚动更新历史
kubectl rollout history deployment/<deployment-name> -n <namespace>

# 检查副本集
kubectl get rs -n <namespace>

# 检查事件
kubectl get events -n <namespace> --sort-by='.lastTimestamp'
```

**解决方案：**
- 检查新 Pod 是否失败（CrashLoopBackOff、ImagePullBackOff）
- 验证就绪探针是否通过
- 检查部署策略设置
- 如果需要，回滚：`kubectl rollout undo deployment/<deployment-name> -n <namespace>`

---

## 问题解决完成标准

仅当以下所有条件都为真时，才将故障排除标记为完成：
- [ ] 症状已与此文件中的一个 issue 部分匹配。
- [ ] `调试步骤` 中的至少一个命令产生了诊断证据。
- [ ] 已应用修复并使用后续的 `kubectl get/describe/logs` 检查进行了验证。
- [ ] 修复窗口后没有出现新的关键警告事件。
- [ ] 使用的任何破坏性命令（重启/回滚/强制删除）已在笔记中说明理由。
