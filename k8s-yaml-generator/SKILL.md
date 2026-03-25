---
name: k8s-yaml-generator
description: 生成、创建或构建 Kubernetes YAML 配置——支持 Deployment、Service、ConfigMap、Ingress、RBAC、StatefulSet、CRD 等资源类型。
---

# Kubernetes YAML 生成器

使用确定性步骤、有界 CRD 研究和强制验证来生成 Kubernetes 配置文件，以输出完整资源。

## 触发指引

当用户要求创建或更新 Kubernetes YAML 时使用此技能，例如：

- "为我的应用生成一个 Deployment + Service 配置。"
- "创建一个 Argo CD Application CRD。"
- "编写一个带有 PVC 模板的 StatefulSet。"
- "生成符合最佳实践的生产级 Kubernetes YAML。"

不要将此技能用于仅验证请求。对于仅验证的工作，请使用 `k8s-yaml-validator`。

## 执行模型

规范性关键词：

- `必须`：必需
- `应该`：默认值，除非用户另有要求
- `可以`：可选

确定性序列：

1. 预检请求和路径/渲染健全性检查。
2. 捕获最低要求的输入。
3. 解析 CRD 引用（仅在涉及 CRD/自定义 API 时执行有界工作流）。
4. 生成带有基线质量检查的 YAML。
5. 运行强制验证（或在工具不可用时使用记录的回退路径）。
6. 交付 YAML 以及明确的验证报告和假设。

如果某一步骤被环境约束阻塞，执行该步骤的回退并继续。

## 1) 预检

在生成之前：

- 确认输出是完整配置还是仅片段。
- 在提供时确认目标 Kubernetes 版本。
- 在使用之前验证任何引用的本地文件路径是否存在。
- 在适用时将资源名称规范化为 DNS-1123 兼容的名称。

预检停止条件：

- 如果缺少必需的核心输入（资源类型、基于 Pod 资源的工作负载镜像，或 CRD kind/apiVersion），请先询问这些。

## 2) 捕获必需的输入

收集：

- 资源类型（`Deployment`、`Service`、`ConfigMap`、CRD kind 等）
- `apiVersion` + `kind`
- 命名空间/范围要求
- 端口、副本数、镜像、探针、存储和密钥/配置需求
- 环境假设（开发/预发布/生产）
- 对于 CRD：项目名称和目标 CRD 版本（如果已知）

安全默认值（在输出中明确说明）：

- 命名空间：`default`（命名空间范围的资源）
- Deployment 副本数：`2`
- Service 类型：`ClusterIP`
- 镜像拉取策略：`IfNotPresent`（除非用户需要强制拉取）

## 3) CRD 查找工作流（有界）

仅为 Kubernetes 内置组之外的自定义 API 运行此步骤。

### 3.1 识别 CRD 目标

提取：

- API 组、版本、kind（例如 `argoproj.io/v1alpha1`、`Application`）
- 请求的产品/版本（例如 Argo CD `v2.9.x`）

### 3.2 Context7 主路径

使用正确的 Context7 工具和负载：

1. `mcp__context7__resolve-library-id`
2. `mcp__context7__query-docs`

示例负载：

```text
工具: mcp__context7__resolve-library-id
libraryName: "argo-cd"
query: "查找 Argo CD Application CRD 模式兼容性的文档"
```

```text
工具: mcp__context7__query-docs
libraryId: "/argoproj/argo-cd/v2.9.0"
query: "apiVersion argoproj.io/v1alpha1 的 Application CRD 必需 spec 字段及最小有效示例"
```

选择规则：

- 优先精确匹配项目/库名称。
- 用户指定版本时优先使用带版本的 `libraryId`。
- 否则使用无版本 ID 并注明版本不确定性。

### 3.3 阈值和停止条件

限制查找以防止无限重试：

- `resolve-library-id`：最多 2 次尝试（主名称 + 一个替代名称）。
- `query-docs`：最多 3 次聚焦查询总计。
- Web 回退：最多 2 次版本特定搜索。

当以下所有条件都为真时提前停止：

- 已识别必需的 CRD 字段。
- 至少找到一个权威示例。
- 版本兼容性已知或明确标记为未知。

当预算耗尽时硬性停止：

- 仅生成经来源验证的字段。
- 将剩余字段标记为 `需要确认`。
- 报告残余风险并请求以下之一：
  - 精确的 CRD 文档 URL，或
  - 集群内省输出（例如当可用时的 `kubectl explain <kind>.spec`）。

### 3.4 回退顺序

使用此顺序：

1. Context7（`resolve-library-id` -> `query-docs`）
2. 通过 Web 搜索获取官方项目文档
3. 集群本地内省（`kubectl explain`，如果集群访问存在）

如果都不可用，提供一个最小化的、明确标记的草稿，不要声称完整的 CRD 正确性。

## 4) YAML 生成规则

应用以下检查：

- 使用明确的、非弃用的 API 版本。
- 在相关资源中包含一致的标签（`app.kubernetes.io/*`）。
- 为命名空间范围的资源包含命名空间。
- 为 Pod 工作负载添加资源请求/限制，除非用户选择退出。
- 在适用时为长期运行的服务添加就绪/存活探针。
- 使用 `securityContext` 默认避免以 root 身份执行。
- 保持多资源排序的依赖安全（例如 ConfigMap 在 Deployment 消费者之前）。

最小标签基线：

```yaml
labels:
  app.kubernetes.io/name: myapp
  app.kubernetes.io/instance: myapp-prod
  app.kubernetes.io/part-of: myplatform
  app.kubernetes.io/managed-by: codex
```

## 5) 强制验证和应急方案

对于完整的配置生成，验证是强制性的。

主路径：

- 调用 `k8s-yaml-validator`。
- 迭代修复 -> 重新验证，直到阻塞问题消失。

每次验证通过后必需的报告：

- `验证模式`：`k8s-yaml-validator` | `脚本回退` | `手动回退`
- `语法`：通过/失败
- `模式`：通过/失败/部分
- `CRD 检查`：通过/失败/部分
- `试运行`：服务器/客户端/跳过
- `剩余阻塞问题`：是/否

应急方案 A：验证器技能不可用

运行直接命令：

```bash
bash devops-skills-plugin/skills/k8s-yaml-validator/scripts/setup_tools.sh
yamllint -c devops-skills-plugin/skills/k8s-yaml-validator/assets/.yamllint <file.yaml>
kubeconform -schema-location default -strict -ignore-missing-schemas -summary <file.yaml>
server_out="$(mktemp)"
client_out="$(mktemp)"
trap 'rm -f "$server_out" "$client_out"' EXIT

if kubectl apply --dry-run=server -f <file.yaml> >"$server_out" 2>&1; then
  echo "server_validation=passed"
elif grep -Eqi "connection refused|no such host|i/o timeout|tls handshake timeout|unable to connect to the server|no configuration has been provided|the server doesn't have a resource type" "$server_out"; then
  echo "server_validation=skipped"
  if kubectl apply --dry-run=client -f <file.yaml> >"$client_out" 2>&1; then
    echo "client_validation=passed"
  else
    echo "client_validation=failed"
    cat "$client_out"
    exit 1
  fi
else
  echo "server_validation=failed"
  cat "$server_out"
  exit 1
fi
```

应急方案 B：本地工具部分不可用

- 运行可用的检查。
- 明确记录跳过的检查。
- 为每个跳过的检查添加残余风险。

应急方案 C：重复验证失败

- 最多 3 次修复/重新验证循环。
- 如果仍然失败，停止并返回：
  - 当前 YAML，
  - 确切的失败错误，
  - 解除阻塞所需的最小用户决策/输入。

验证例外：

- 仅片段或仅文档请求可以跳过完整验证，但输出必须说明 `验证状态：已跳过（原因）`。

## 6) 交付约定

最终输出必须包括：

1. 生成的 YAML。
2. 生成的内容（资源列表、命名空间/范围）。
3. 所需格式的验证报告。
4. 使用的假设和默认值。
5. 使用的参考：
   - 使用的 Context7 ID/查询（用于 CRD）
   - 使用的外部文档/搜索
   - 跳过/缺失的项目和影响

建议的后续命令：

```bash
kubectl apply -f <filename>.yaml
kubectl get <resource-type> <name> -n <namespace>
kubectl describe <resource-type> <name> -n <namespace>
```

## 7) 典型示例流程

### 示例 A：内置资源（Deployment + Service）

1. 捕获应用镜像、端口、副本数、命名空间。
2. 使用一致的标签/选择器生成 Deployment 和 Service。
3. 使用 `k8s-yaml-validator` 验证。
4. 返回 YAML + 验证报告 + 假设。

### 示例 B：CRD 资源（Argo CD Application）

1. 提取 `argoproj.io/v1alpha1` + `Application`。
2. 运行有界 Context7 查找（`resolve-library-id` 然后 `query-docs`）。
3. 如果需要，执行有界 Web 回退。
4. 仅使用验证字段生成 CRD YAML。
5. 验证，报告任何部分验证，并返回残余风险。

## 8) 完成定义

仅当所有适用的检查通过时，执行才算完成：

- 触发用例正确（生成，不是仅验证）。
- 已捕获必需的输入或明确的假设已记录。
- CRD 查找遵循有界阈值和停止条件。
- 工具名称和命令路径有效且一致。
- 完整配置已验证（或回退路径已记录残余风险）。
- 最终响应包括 YAML、验证报告、假设和参考。
