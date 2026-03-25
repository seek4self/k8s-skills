# Kubernetes 资源模式

此技能生成的所有资源的规范 YAML 模式。每个部分显示具有安全默认值的完整模式，列出必填字段，并指出常见错误。

---

## Deployment

**必填字段：** `apiVersion`, `kind`, `metadata.name`, `spec.selector`, `spec.template`, `spec.template.spec.containers`

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: my-app
  namespace: default
  labels:
    app.kubernetes.io/name: my-app
    app.kubernetes.io/instance: my-app
    app.kubernetes.io/version: "1.0.0"
    app.kubernetes.io/part-of: my-app
    app.kubernetes.io/managed-by: kubectl
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: my-app
  template:
    metadata:
      labels:
        app.kubernetes.io/name: my-app   # 必须匹配 selector.matchLabels
    spec:
      containers:
      - name: my-app
        image: my-app:1.0.0
        imagePullPolicy: IfNotPresent
        ports:
        - name: http
          containerPort: 8080
        resources:
          requests:
            memory: "128Mi"
            cpu: "100m"
          limits:
            memory: "256Mi"
            cpu: "500m"
```

**常见错误：**
- `selector.matchLabels` 必须是 `template.metadata.labels` 的子集 —— 不匹配会导致 `Invalid value` 错误
- `selector` 创建后不可变；更改它需要删除并重新创建 Deployment
- 缺少 `resources.limits` 会导致 Pod 在没有任何约束的情况下被调度

---

## Service

**必填字段：** `apiVersion`, `kind`, `metadata.name`, `spec.ports`, `spec.selector`

```yaml
# ClusterIP（默认，仅内部）
apiVersion: v1
kind: Service
metadata:
  name: my-app
  namespace: default
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: my-app
  ports:
  - name: http
    port: 80          # Service 上暴露的端口
    targetPort: http  # Pod 上的命名端口或数字
    protocol: TCP
---
# NodePort（通过节点 IP + 端口外部访问）
apiVersion: v1
kind: Service
metadata:
  name: my-app-nodeport
  namespace: default
spec:
  type: NodePort
  selector:
    app.kubernetes.io/name: my-app
  ports:
  - name: http
    port: 80
    targetPort: http
    nodePort: 30080   # 30000–32767；省略以自动分配
---
# LoadBalancer（通过云 LB 外部访问）
apiVersion: v1
kind: Service
metadata:
  name: my-app-lb
  namespace: default
spec:
  type: LoadBalancer
  selector:
    app.kubernetes.io/name: my-app
  ports:
  - name: http
    port: 80
    targetPort: http
```

**常见错误：**
- `targetPort` 必须匹配 Pod 配置中定义的 `containerPort` 名称或数字
- `selector` 必须匹配 Pod 上的标签，而不是 Deployment 本身的标签

---

## StatefulSet

**必填字段：** `spec.serviceName`（必须匹配无头 Service）、`spec.selector`、`spec.template`、`volumeClaimTemplates`（如果使用持久存储）

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: my-db
  namespace: default
spec:
  serviceName: my-db-headless   # 必须引用无头 Service（clusterIP: None）
  replicas: 3
  podManagementPolicy: OrderedReady  # 或 Parallel 以加快扩展速度
  selector:
    matchLabels:
      app.kubernetes.io/name: my-db
  template:
    metadata:
      labels:
        app.kubernetes.io/name: my-db
    spec:
      containers:
      - name: my-db
        image: postgres:15
        volumeMounts:
        - name: data
          mountPath: /var/lib/postgresql/data
  volumeClaimTemplates:
  - metadata:
      name: data
    spec:
      accessModes:
      - ReadWriteOnce
      storageClassName: standard
      resources:
        requests:
          storage: 10Gi
```

**常见错误：**
- `volumeClaimTemplates` 是不可变的；要调整大小，请删除 StatefulSet（保留 Pod），更新 PVC，然后重新创建
- 无头 Service（`clusterIP: None`）必须在 StatefulSet 之前存在，否则 Pod 将保持 Pending
- Pod DNS：`<pod>.<serviceName>.<namespace>.svc.cluster.local`

---

## DaemonSet

**必填字段：** `spec.selector`、`spec.template`

```yaml
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: my-agent
  namespace: default
spec:
  selector:
    matchLabels:
      app.kubernetes.io/name: my-agent
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
  template:
    metadata:
      labels:
        app.kubernetes.io/name: my-agent
    spec:
      tolerations:
      - key: node-role.kubernetes.io/control-plane
        effect: NoSchedule
      containers:
      - name: my-agent
        image: my-agent:1.0.0
        resources:
          requests:
            memory: "64Mi"
            cpu: "50m"
          limits:
            memory: "128Mi"
            cpu: "200m"
```

**常见错误：**
- DaemonSet 默认在每个节点上运行；使用 `tolerations` + `nodeSelector` 限制到特定节点
- 没有对 control-plane 污点的 `tolerations`，Pod 将不会在控制平面节点上运行

---

## Job

**必填字段：** `spec.template.spec.containers`、`spec.template.spec.restartPolicy`（必须是 `Never` 或 `OnFailure`）

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: my-batch-job
  namespace: default
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 3
  ttlSecondsAfterFinished: 300   # 5 分钟后自动删除
  template:
    spec:
      restartPolicy: Never   # Never 或 OnFailure；不是 Always
      containers:
      - name: my-job
        image: my-job:1.0.0
        resources:
          requests:
            memory: "128Mi"
            cpu: "100m"
          limits:
            memory: "256Mi"
            cpu: "500m"
```

**常见错误：**
- `restartPolicy: Always` 在 Job 中是禁止的 —— 使用 `Never` 或 `OnFailure`
- 没有 `ttlSecondsAfterFinished`，已完成的 Job 及其 Pod 将无限期累积

---

## CronJob

**必填字段：** `spec.schedule`、`spec.jobTemplate`

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: my-cron
  namespace: default
spec:
  schedule: "0 2 * * *"           # 每天 02:00 UTC
  timeZone: "UTC"                  # 显式时区（K8s 1.27+ GA）
  concurrencyPolicy: Forbid        # Allow、Forbid 或 Replace
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 1
  startingDeadlineSeconds: 600
  jobTemplate:
    spec:
      backoffLimit: 2
      ttlSecondsAfterFinished: 600
      template:
        spec:
          restartPolicy: OnFailure
          containers:
          - name: my-cron
            image: my-job:1.0.0
            resources:
              requests:
                memory: "64Mi"
                cpu: "50m"
              limits:
                memory: "128Mi"
                cpu: "200m"
```

**常见错误：**
- `schedule` 默认使用 UTC；使用 `timeZone` 指定本地时区
- `concurrencyPolicy: Allow`（默认）如果运行时间超过间隔，可能会导致 Job 堆积

---

## ConfigMap

**必填字段：** `apiVersion`, `kind`, `metadata.name`

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: my-app-config
  namespace: default
immutable: false   # 设置为 true 以防止意外更改
data:
  KEY: value
  config.yaml: |
    server:
      port: 8080
binaryData:
  logo.png: <base64 编码字节>   # 对非 UTF-8 内容使用 binaryData
```

**常见错误：**
- `data` 值必须是字符串；对二进制内容使用 `binaryData`
- `immutable: true` 阻止更新；重新创建后必须手动重启 Pod

---

## Secret

**必填字段：** `apiVersion`, `kind`, `metadata.name`, `type`

```yaml
# Opaque（任意键值对）
apiVersion: v1
kind: Secret
metadata:
  name: my-app-secret
  namespace: default
type: Opaque
immutable: false
data:
  username: bXktdXNlcg==      # base64 编码；echo -n 'my-user' | base64
  password: c2VjcmV0          # base64 编码
---
# TLS secret（用于 Ingress TLS）
apiVersion: v1
kind: Secret
metadata:
  name: my-app-tls
  namespace: default
type: kubernetes.io/tls
data:
  tls.crt: <base64 编码证书>
  tls.key: <base64 编码密钥>
```

**常见错误：**
- `data` 中的值必须是 base64 编码的；对纯文本使用 `stringData`（Kubernetes 处理编码）
- `stringData` 是只写的；它总是作为 base64 在 `data` 中读回

---

## PersistentVolumeClaim

**必填字段：** `spec.accessModes`、`spec.resources.requests.storage`

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: my-data-pvc
  namespace: default
spec:
  accessModes:
  - ReadWriteOnce    # RWO（单节点）、RWX（多节点）、ROX（只读多节点）
  storageClassName: standard
  resources:
    requests:
      storage: 10Gi
```

**常见错误：**
- `accessModes` 必须匹配 StorageClass/PV 支持的内容；`ReadWriteMany` 需要特定的存储后端
- PVC 配置（除 `resources.requests.storage` 外）在绑定后是不可变的

---

## Ingress

**必填字段：** `spec.rules`

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: my-ingress
  namespace: default
spec:
  ingressClassName: nginx    # K8s 1.18+ 必需；不要使用已弃用的注解
  tls:
  - hosts:
    - my-app.example.com
    secretName: my-app-tls
  rules:
  - host: my-app.example.com
    http:
      paths:
      - path: /
        pathType: Prefix   # Prefix、Exact 或 ImplementationSpecific
        backend:
          service:
            name: my-app
            port:
              name: http
```

**常见错误：**
- 使用 `ingressClassName` 字段，而不是已弃用的 `kubernetes.io/ingress.class` 注解
- `pathType: ImplementationSpecific` 行为因控制器而异；首选 `Prefix` 或 `Exact`

---

## NetworkPolicy

**必填字段：** `spec.podSelector`（空 = 选择命名空间中的所有 Pod）

```yaml
# 默认拒绝所有入站和出站
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-all
  namespace: default
spec:
  podSelector: {}
  policyTypes:
  - Ingress
  - Egress
---
# 允许来自特定命名空间的入站
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-from-monitoring
  namespace: default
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
---
# 仅允许出站 DNS
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-egress-dns
  namespace: default
spec:
  podSelector: {}
  policyTypes:
  - Egress
  egress:
  - ports:
    - protocol: UDP
      port: 53
    - protocol: TCP
      port: 53
```

**常见错误：**
- NetworkPolicy 是累加的：多个策略联合它们的规则；未被任何策略选择的 Pod 没有限制
- 在添加允许规则之前始终创建 `default-deny-all` 以避免漏洞
- 忘记允许出站 DNS（端口 53）会破坏服务发现

---

## ServiceAccount

**必填字段：** `apiVersion`, `kind`, `metadata.name`

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: my-app
  namespace: default
automountServiceAccountToken: false   # 对不需要 API 访问的工作负载禁用
imagePullSecrets:
- name: my-registry-secret   # 将拉取密钥附加到 SA 而不是每个 Pod
```

---

## Role / ClusterRole

```yaml
# 命名空间范围
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: my-app-role
  namespace: default
rules:
- apiGroups: [""]          # "" = 核心 API 组
  resources: ["configmaps"]
  verbs: ["get", "list", "watch"]
- apiGroups: [""]
  resources: ["secrets"]
  resourceNames: ["my-app-secret"]   # 限制为命名资源
  verbs: ["get"]
---
# 集群范围
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: my-app-reader
rules:
- apiGroups: [""]
  resources: ["nodes", "namespaces"]
  verbs: ["get", "list", "watch"]
```

---

## RoleBinding / ClusterRoleBinding

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: my-app-rolebinding
  namespace: default
subjects:
- kind: ServiceAccount
  name: my-app
  namespace: default
roleRef:
  kind: Role           # Role 或 ClusterRole
  name: my-app-role
  apiGroup: rbac.authorization.k8s.io
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: my-app-clusterrolebinding
subjects:
- kind: ServiceAccount
  name: my-app
  namespace: default
roleRef:
  kind: ClusterRole
  name: my-app-reader
  apiGroup: rbac.authorization.k8s.io
```

**常见错误：**
- `roleRef` 是不可变的；更改它需要删除并重新创建绑定
- 对命名空间范围的访问使用 `Role`+`RoleBinding`；对集群范围的访问使用 `ClusterRole`+`ClusterRoleBinding`
- `ClusterRole` 可以与 `RoleBinding` 绑定以将其限制在一个命名空间

---

## HorizontalPodAutoscaler (v2)

**必填字段：** `spec.scaleTargetRef`、`spec.minReplicas`、`spec.maxReplicas`、`spec.metrics`

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: my-app-hpa
  namespace: default
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: my-app
  minReplicas: 2
  maxReplicas: 10
  metrics:
  - type: Resource
    resource:
      name: cpu
      target:
        type: Utilization
        averageUtilization: 70
  - type: Resource
    resource:
      name: memory
      target:
        type: Utilization
        averageUtilization: 80
```

**常见错误：**
- 使用 `autoscaling/v2`（自 Kubernetes v1.23 起可用，稳定）；`autoscaling/v2beta2` 已弃用
- HPA 要求在容器上设置 `resources.requests`；没有请求，无法计算 CPU/内存利用率

---

## PodDisruptionBudget

**必填字段：** `spec.selector`、`minAvailable` 或 `maxUnavailable` 之一

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: my-app-pdb
  namespace: default
spec:
  minAvailable: 1     # 或使用 maxUnavailable；不能同时使用
  selector:
    matchLabels:
      app.kubernetes.io/name: my-app
```

**常见错误：**
- 使用 `policy/v1`（自 K8s 1.21 起 GA）；`policy/v1beta1` 已移除
- 设置 `minAvailable` 等于 `replicas` 会阻止所有自愿中断（节点耗尽失败）

---

## Namespace

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: my-namespace
  labels:
    kubernetes.io/metadata.name: my-namespace   # K8s 1.21+ 自动设置
```

---

## ResourceQuota

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: my-namespace-quota
  namespace: my-namespace
spec:
  hard:
    requests.cpu: "4"
    requests.memory: 8Gi
    limits.cpu: "8"
    limits.memory: 16Gi
    pods: "20"
    services: "10"
    persistentvolumeclaims: "10"
```

---

## LimitRange

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: my-namespace-limits
  namespace: my-namespace
spec:
  limits:
  - type: Container
    default:          # 当容器未设置限制时应用
      cpu: "500m"
      memory: "256Mi"
    defaultRequest:   # 当容器未设置请求时应用
      cpu: "100m"
      memory: "128Mi"
    max:
      cpu: "2"
      memory: "2Gi"
    min:
      cpu: "50m"
      memory: "64Mi"
  - type: PersistentVolumeClaim
    max:
      storage: 50Gi
    min:
      storage: 1Gi
```
