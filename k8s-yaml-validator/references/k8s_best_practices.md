# Kubernetes YAML 最佳实践

## 通用 YAML 最佳实践

### 格式和样式
- 使用 2 个空格缩进（不是制表符）
- 尽可能保持每行少于 80 个字符
- 键使用小写
- 对包含特殊字符的字符串值加引号
- 始终指定 apiVersion 和 kind
- 为所有资源包含 metadata.name

### 资源组织
- 每个文件一个资源，以保证清晰（除非逻辑上需要分组）
- 使用 `---` 分隔单个文件中的多个资源
- 文件名应具有描述性：`<资源类型>-<名称>.yaml`

## Kubernetes 特定最佳实践

### 元数据
```yaml
metadata:
  name: my-app
  namespace: production
  labels:
    app: my-app
    version: v1.0.0
    component: backend
    managed-by: kubectl
  annotations:
    description: "Backend service for my-app"
```

### 标签和选择器
- 始终包含 `app` 标签
- 在资源间使用一致的标签键
- 包含版本标签用于滚动更新跟踪
- 选择器必须与 Pod 标签完全匹配

### 资源限制和请求
始终同时指定 requests 和 limits：
```yaml
resources:
  requests:
    memory: "64Mi"
    cpu: "250m"
  limits:
    memory: "128Mi"
    cpu: "500m"
```

### 探针
始终定义存活和就绪探针：
```yaml
livenessProbe:
  httpGet:
    path: /health
    port: 8080
  initialDelaySeconds: 30
  periodSeconds: 10

readinessProbe:
  httpGet:
    path: /ready
    port: 8080
  initialDelaySeconds: 5
  periodSeconds: 5
```

### 安全
```yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 1000
  readOnlyRootFilesystem: true
  allowPrivilegeEscalation: false
  capabilities:
    drop:
      - ALL
```

### 镜像管理
```yaml
image: registry.example.com/my-app:v1.2.3  # 始终使用特定标签
imagePullPolicy: IfNotPresent  # 对于 :latest 使用 Always
```

## 常见验证问题

### 缺少必填字段
- `apiVersion` 和 `kind` 始终是必需的
- `metadata.name` 对所有资源都是必需的
- `spec.selector` 必须为 Deployments/Services 指定
- `spec.template.spec.containers` 必须至少有一个容器

### 选择器不匹配
Deployment 选择器必须匹配 Pod 模板标签：
```yaml
# Deployment
spec:
  selector:
    matchLabels:
      app: my-app  # 必须与下面的 Pod 标签匹配
  template:
    metadata:
      labels:
        app: my-app  # 必须与上面的选择器匹配
```

### 无效值
- CPU：使用 millicore 表示法（例如，"500m"）或分数（例如，"0.5"）
- 内存：使用 Mi、Gi 表示法（例如，"512Mi"）
- 端口号：必须是 1-65535
- DNS 名称：必须是小写字母数字加连字符

### 命名空间问题
- 并非所有资源都有命名空间（例如，ClusterRole、PersistentVolume）
- 服务必须与它们所针对的 Pod 在同一命名空间中
- 如果未指定，默认命名空间是 "default"

## CRD 特定注意事项

### API 版本兼容性
- 检查集群中安装的 CRD 版本
- 为 CRD 使用正确的 apiVersion
- 注意弃用（例如，v1alpha1 → v1beta1 → v1）

### 必填字段
- CRD 通常在 spec 中有自定义必填字段
- 查看 CRD 文档了解字段要求
- 使用 kubectl explain <kind> 查看字段文档

### 验证
- CRD 可能有自定义验证规则
- OpenAPI 模式验证在较新的 K8s 版本中更严格
- 使用 dry-run 在应用前捕获验证错误

## 弃用警告

### 常见弃用 API
- `extensions/v1beta1` → `apps/v1`（Deployments、DaemonSets）
- `networking.k8s.io/v1beta1` → `networking.k8s.io/v1`（Ingress）
- `policy/v1beta1` → `policy/v1`（PodDisruptionBudget）

始终使用最新的稳定 API 版本。
