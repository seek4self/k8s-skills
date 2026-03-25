# Kubernetes 安全模式

此技能生成的所有资源的安全加固参考。

---

## Pod 级 securityContext

应用于 Deployments/StatefulSets/DaemonSets 中的 `spec.template.spec.securityContext`。

```yaml
securityContext:
  runAsNonRoot: true           # 拒绝以 root 身份运行的容器 (UID 0)
  runAsUser: 1000              # 特定的 UID；当 runAsNonRoot: true 时必须是非零
  runAsGroup: 3000             # 主进程的 GID
  fsGroup: 2000                # 卷挂载的 GID；文件将由该 GID 组拥有
  fsGroupChangePolicy: OnRootMismatch   # 仅在所有者/模式不匹配时执行 chown（更快）
  supplementalGroups: [4000]   # 进程的附加 GID
  seccompProfile:
    type: RuntimeDefault       # 使用节点的默认 seccomp 配置文件（推荐）
    # type: Localhost          # 从节点加载自定义配置文件
    # localhostProfile: profiles/my-profile.json
    # type: Unconfined         # 无 seccomp 过滤（生产中避免使用）
  sysctls: []                  # 仅允许安全的 sysctls；空是最安全的
```

**关键点：**
- `runAsNonRoot: true` 在准入时强制执行；镜像的 USER 必须是非零
- `fsGroup` 对可写卷挂载是必需的；没有它，挂载的卷可能无法被进程写入
- `seccompProfile: RuntimeDefault` 添加重要的系统调用过滤，对应用程序影响最小

---

## 容器级 securityContext

应用于 `spec.template.spec.containers[*].securityContext`。

```yaml
securityContext:
  allowPrivilegeEscalation: false   # 防止获得比父进程更多权限（始终设置为 false）
  readOnlyRootFilesystem: true       # 将容器根文件系统挂载为只读
  runAsNonRoot: true                 # 覆盖 Pod 级别的设置
  runAsUser: 1000                    # 覆盖 Pod 级别的设置
  capabilities:
    drop:
    - ALL                            # 丢弃所有 Linux 能力
    add:
    - NET_BIND_SERVICE               # 仅重新添加所需的（绑定端口 <1024）
  privileged: false                  # 生产中永远不要设置为 true
  procMount: Default                 # 默认；仅在容器中的容器时使用 Unmasked
  seccompProfile:
    type: RuntimeDefault             # 覆盖 Pod 级别的设置
```

**每个容器推荐的最低设置：**
```yaml
securityContext:
  allowPrivilegeEscalation: false
  readOnlyRootFilesystem: true
  capabilities:
    drop:
    - ALL
```

**当 `readOnlyRootFilesystem: true` 需要临时空间时**，添加 `emptyDir` 卷：
```yaml
volumeMounts:
- name: tmp
  mountPath: /tmp
volumes:
- name: tmp
  emptyDir: {}
```

---

## NetworkPolicy 模式

### 默认拒绝所有（首先在每个命名空间中应用）

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: my-namespace
spec:
  podSelector: {}
  policyTypes:
  - Ingress
  - Egress
```

### 仅允许来自同一命名空间的入站

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-same-namespace
  namespace: my-namespace
spec:
  podSelector: {}
  policyTypes:
  - Ingress
  ingress:
  - from:
    - podSelector: {}   # 同一命名空间中的任何 Pod
```

### 允许来自特定命名空间的入站（例如，监控）

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-from-monitoring
  namespace: my-namespace
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: my-app
  policyTypes:
  - Ingress
  ingress:
  - from:
    - namespaceSelector:
        matchLabels:
          kubernetes.io/metadata.name: monitoring
      podSelector:
        matchLabels:
          app.kubernetes.io/name: prometheus   # 两个条件必须为真（AND）
```

### 仅允许出站 DNS + 特定服务

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-egress-selective
  namespace: my-namespace
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: my-app
  policyTypes:
  - Egress
  egress:
  - ports:   # DNS —— 服务发现始终需要
    - protocol: UDP
      port: 53
    - protocol: TCP
      port: 53
  - to:
    - podSelector:
        matchLabels:
          app.kubernetes.io/name: my-db
    ports:
    - protocol: TCP
      port: 5432
```

**关键点：**
- 在 `from`/`to` 中，多个项目是 OR 关系；在一个项目中，`namespaceSelector` + `podSelector` 是 AND 关系
- 始终允许出站 DNS（端口 53 UDP+TCP），否则 Pod DNS 查找将失败
- 在添加允许规则之前应用 `default-deny-all`

---

## 最小 RBAC

### 何时使用 Role vs ClusterRole

| 场景 | 使用 |
|---|---|
| 访问一个命名空间中的资源 | `Role` + `RoleBinding` |
| 访问所有命名空间中的资源 | `ClusterRole` + `ClusterRoleBinding` |
| 在多个命名空间中重用相同权限 | `ClusterRole` + `RoleBinding`（每个命名空间） |
| 节点级或非命名空间资源 | `ClusterRole` + `ClusterRoleBinding` |

### 聚合 ClusterRoles

使用聚合来扩展内置角色而不修改它们：

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: my-custom-viewer
  labels:
    rbac.authorization.k8s.io/aggregate-to-view: "true"   # 扩展 'view' ClusterRole
rules:
- apiGroups: ["my.custom.io"]
  resources: ["myresources"]
  verbs: ["get", "list", "watch"]
```

### 最小权限原则

```yaml
rules:
# 好：特定资源、特定动词、特定名称
- apiGroups: [""]
  resources: ["secrets"]
  resourceNames: ["only-this-secret"]
  verbs: ["get"]

# 避免：通配符动词或资源
- apiGroups: ["*"]
  resources: ["*"]
  verbs: ["*"]
```

---

## ImagePullSecrets 和私有仓库

### 附加到 ServiceAccount（推荐 —— 适用于所有使用该 SA 的 Pod）

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: my-app
  namespace: default
imagePullSecrets:
- name: my-registry-secret
```

### 直接附加到 Pod（当 SA 方法不适用时使用）

```yaml
spec:
  imagePullSecrets:
  - name: my-registry-secret
```

### 创建拉取密钥

```bash
kubectl create secret docker-registry my-registry-secret \
  --docker-server=registry.example.com \
  --docker-username=my-user \
  --docker-password=my-password \
  --namespace=default
```

---

## ServiceAccount Token 自动挂载

默认情况下，Kubernetes 将 ServiceAccount token 挂载到每个 Pod 的 `/var/run/secrets/kubernetes.io/serviceaccount/`。对不需要 API 服务器访问的工作负载禁用此功能：

```yaml
# 在 ServiceAccount 上禁用（适用于所有使用它的 Pod）
apiVersion: v1
kind: ServiceAccount
metadata:
  name: my-app
  namespace: default
automountServiceAccountToken: false
```

```yaml
# 在 Pod/Deployment 上覆盖（优先于 ServiceAccount 设置）
spec:
  template:
    spec:
      automountServiceAccountToken: false
```

**何时保持启用：**
- 监视/修改 Kubernetes 资源的 Operators 和控制器
- 使用集群内配置的应用程序 (`rest.InClusterConfig()`)
- 需要 API 访问的注入 sidecar 的服务网格

**何时禁用它：**
- Web 应用程序、API 和无状态服务
- 没有集群 API 交互的批处理作业
- 任何未使用该令牌的工作负载

---

## 完整的加固 Pod 模板

组合所有模式以创建生产就绪的 Pod 模板：

```yaml
spec:
  serviceAccountName: my-app
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 1000
    fsGroup: 2000
    seccompProfile:
      type: RuntimeDefault
  containers:
  - name: my-app
    image: my-app:1.0.0
    imagePullPolicy: IfNotPresent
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
    livenessProbe:
      httpGet:
        path: /healthz
        port: http
      initialDelaySeconds: 10
      periodSeconds: 15
      failureThreshold: 3
    readinessProbe:
      httpGet:
        path: /readyz
        port: http
      initialDelaySeconds: 5
      periodSeconds: 10
      failureThreshold: 3
    volumeMounts:
    - name: tmp
      mountPath: /tmp
  volumes:
  - name: tmp
    emptyDir: {}
```
