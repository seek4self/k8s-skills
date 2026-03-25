---
name: k8s-yaml-validator
description: 验证、检查、审计或试运行 Kubernetes 配置文件（Deployment、Service、ConfigMap、CRD 等）。
---

# Kubernetes YAML 验证器

## 概述

此技能为 Kubernetes YAML 资源提供全面的验证工作流程，结合语法检查、模式验证、集群试运行测试和智能 CRD 文档查找。在应用到集群之前，自信地验证任何 Kubernetes 配置。

**重要：这是一个仅报告的验证工具。** 不要修改文件，不要使用 Edit 工具，不要使用 AskUserQuestion 提供修复。生成包含建议修复的综合验证报告，以 before/after 代码块形式展示，然后让用户决定下一步做什么。

## 触发短语

当提示如下内容时使用此技能：
- "在部署前验证这个 Kubernetes YAML。"
- "检查这些配置文件并报告问题。"
- "检查这个 CRD 配置并解释模式问题。"
- "对此配置运行试运行检查。"
- "在此多文档 YAML 中查找行级错误。"

## 何时使用此技能

在以下情况下调用此技能：
- 在应用到集群之前验证 Kubernetes YAML 文件
- 调试 YAML 语法或格式错误
- 使用自定义资源定义（CRD）并需要文档
- 执行试运行测试以捕获准入控制器错误
- 确保 YAML 遵循 Kubernetes 最佳实践
- 了解配置中存在哪些验证错误（仅报告，用户手动修复）
- 用户要求"验证"、"检查"或"测试" Kubernetes YAML 文件

## 只读边界（强制）

此技能严格仅用于报告：
- 不要修改任何用户文件。
- 不要运行 Edit 进行修复。
- 不要请求应用修复的权限。
- 要在报告中以建议形式提供 before/after 代码片段。

## 确定性路径设置

使用显式路径运行，以便命令可重复：

```bash
REPO_ROOT="$(git rev-parse --show-toplevel 2>/dev/null)"
SKILL_DIR="$REPO_ROOT/devops-skills-plugin/skills/k8s-yaml-validator"
TARGET_FILE="$REPO_ROOT/<relative/path/to/file.yaml>"
```

路径检查：
- 如果 `REPO_ROOT` 为空，停止并询问仓库根目录。
- 如果 `SKILL_DIR` 不存在，停止并报告路径不匹配。
- 如果 `TARGET_FILE` 不存在，停止并询问正确的文件。

## 验证工作流程

遵循此顺序验证工作流程。每个阶段捕获不同类型的问题：

### 阶段 0：预验证设置（确定性资源计数）

在运行验证器之前，使用捆绑脚本计数文档：

```bash
python3 "$SKILL_DIR/scripts/count_yaml_documents.py" "$TARGET_FILE"
```

预期输出（示例）：
```json
{
  "file": ".../manifests.yaml",
  "documents": 3,
  "separators": 2
}
```

门控规则：
- 如果 `documents >= 3`，在阶段 1 之前加载 `references/validation_workflow.md`。
- 始终在最终报告摘要中包含文档计数。
- 如果 `python3` 不可用，使用回退：
```bash
awk 'BEGIN{d=0;seen=0} /^[[:space:]]*---[[:space:]]*$/ {if(seen){d++;seen=0}; next} /^[[:space:]]*#/ {next} NF{seen=1} END{if(seen)d++; print d}' "$TARGET_FILE"
```
并在报告中将计数标记为 `estimated`。

### 阶段 1：工具检查

在开始验证之前，验证必需的工具是否已安装：

```bash
bash "$SKILL_DIR/scripts/setup_tools.sh"
```

必需的工具：
- **yamllint**：YAML 语法和样式检查
- **kubeconform**：支持 CRD 的 Kubernetes 模式验证
- **kubectl**：集群试运行测试（可选但推荐）

如果缺少工具，显示脚本输出中的安装指导，并使用可用工具继续。在报告中记录缺少的工具和跳过的阶段。

### 阶段 2：YAML 语法验证

使用 yamllint 验证 YAML 语法和格式：

```bash
yamllint -c "$SKILL_DIR/assets/.yamllint" "$TARGET_FILE"
```

**捕获的常见问题：**
- 缩进错误（制表符 vs 空格）
- 尾随空白
- 行长度违规
- 语法错误
- 重复键

**报告方法：**
- 报告带有 file:line 引用的所有语法问题
- 对于可修复的问题，显示建议的 before/after 代码块
- 继续到下一个验证阶段以在报告前收集所有问题

### 阶段 3：CRD 检测和文档查找

在模式验证之前，检测 YAML 是否包含自定义资源定义：

```bash
bash "$SKILL_DIR/scripts/detect_crd_wrapper.sh" "$TARGET_FILE"
```

包装脚本通过创建临时虚拟环境自动处理 Python 依赖（如果 PyYAML 不可用）。

**弹性解析：** 该脚本对单个文档中的语法错误具有弹性。如果多文档 YAML 文件有一些有效和一些无效的文档，脚本将：
- 解析有效文档并检测其 CRD
- 报告无效文档的错误但继续处理
- 这匹配 kubeconform 的行为，即使 1/3 有语法错误也能验证 2/3 的资源

脚本输出包含资源信息和解析状态的 JSON：
```json
{
  "resources": [
    {
      "kind": "Certificate",
      "apiVersion": "cert-manager.io/v1",
      "group": "cert-manager.io",
      "version": "v1",
      "isCRD": true,
      "name": "example-cert"
    }
  ],
  "parseErrors": [
    {
      "document": 1,
      "start_line": 2,
      "error_line": 6,
      "error": "mapping values are not allowed in this context"
    }
  ],
  "summary": {
    "totalDocuments": 3,
    "parsedSuccessfully": 2,
    "parseErrors": 1,
    "crdsDetected": 1
  }
}
```

**对于每个检测到的 CRD：**

1. **首先尝试 Context7 MCP（首选）：**
   - 解析库：
     - 工具：`mcp__context7__resolve-library-id`
     - `libraryName`：CRD 项目名称（例如：`cert-manager` 对应 `cert-manager.io`）
   - 查询文档：
     - 工具：`mcp__context7__query-docs`
     - `libraryId`：上一步解析的库 ID
     - `query`：包含 CRD kind、group 和 version（例如：`Certificate cert-manager.io v1 spec 中的必需字段`）

2. **如果 Context7 失败或返回 insufficient details，回退到 `web.search_query`：**
   ```
   搜索查询模式：
   "<kind>" "<group>" kubernetes CRD "<version>" documentation spec

   示例：
   "Certificate" "cert-manager.io" kubernetes CRD "v1" documentation spec
   ```

3. **提取关键信息：**
   - `spec` 中的必需字段
   - 字段类型和验证规则
   - 文档中的示例
   - 版本特定的更改或弃用

**通过 kubeconform 进行二级 CRD 检测：** 如果 `detect_crd_wrapper.sh` 无法识别 CRD（例如，所有文档都有语法错误），但 kubeconform 仍然验证 CRD 资源，无论如何都要查找该 CRD 的文档。解析 kubeconform 输出以识别验证的 CRD，并执行 Context7/`web.search_query` 查找。

**为什么这很重要：** CRD 具有标准 Kubernetes 验证工具中不可用的自定义模式。了解 CRD 的 spec 要求可以防止验证错误并确保正确的资源配置。

### 阶段 4：模式验证

使用 kubeconform 根据 Kubernetes 模式进行验证：

```bash
kubeconform \
  -schema-location default \
  -schema-location 'https://raw.githubusercontent.com/datreeio/CRDs-catalog/main/{{.Group}}/{{.ResourceKind}}_{{.ResourceAPIVersion}}.json' \
  -strict \
  -ignore-missing-schemas \
  -summary \
  -verbose \
  "$TARGET_FILE"
```

**选项解释：**
- `-strict`：拒绝未知字段（推荐用于生产 - 捕获拼写错误）
- `-ignore-missing-schemas`：跳过没有可用模式的 CRD 验证
- `-kubernetes-version 1.30.0`：针对特定 K8s 版本进行验证

**捕获的常见问题：**
- 无效的 apiVersion 或 kind
- 缺少必需字段
- 错误的字段类型
- 无效的枚举值
- 未知字段（使用 -strict）

**对于 CRD：** 如果 kubeconform 报告"no schema found"，这是预期的。使用阶段 3 的文档手动验证 spec 字段。

**kubeconform 行号行为 —— 两种不同情况：**

kubeconform 不报告文件绝对行号。您必须转换：

1. **解析错误**（例如 `error converting YAML to JSON: yaml: line N`）：
   - `N` 是**文档相对**（该文档内容中的第 N 行）。
   - 转换为文件绝对：`file_line = doc_start_line + N - 1`
   - `doc_start_line` 来自 `detect_crd_wrapper.sh` 输出中的 `start_line` 字段。
   - 示例：文档从文件第 4 行开始，kubeconform 说 `yaml: line 5` →
     文件绝对行 = 4 + 5 − 1 = **第 8 行**（匹配 yamllint 输出）。

2. **模式验证错误**（例如 `got string, want integer`）：
   - kubeconform 仅报告 **JSON 路径**，没有行号。
   - 示例：`at '/spec/template/spec/containers/0/ports/0/containerPort': got string, want integer`
   - 要查找行：在 YAML 文件中搜索字段名称（例如 `containerPort`），使用周围上下文的文件绝对行号。

即使在从 kubeconform 的文档相对输出转换时，也要始终在验证报告中呈现文件绝对行号。

### 阶段 5：集群试运行（如果可用）

**重要：始终首先尝试服务器端试运行。** 服务器端验证比客户端捕获更多问题，因为它通过准入控制器和 webhook 运行。

**决策树：**

```
1. 首先尝试服务器端试运行：
   kubectl apply --dry-run=server -f "$TARGET_FILE"

   └─ 如果成功 → 使用结果，继续到阶段 6

   └─ 如果因连接错误失败（例如，"connection refused"、
      "unable to connect"、"no configuration"）：
      │
      ├─ 2. 尝试客户端试运行（仅解析回退）：
      │     kubectl apply --dry-run=client --validate=false -f "$TARGET_FILE"
      │
      │     ├─ 如果成功：
      │     │    在报告中记录："服务器端验证已跳过（无集群访问）；客户端回退在仅解析模式下运行"
      │     │
      │     └─ 如果因发现/openapi 错误失败（例如，"unable to recognize"、
      │        "failed to download openapi"、"couldn't get current server API group list"）：
      │        在报告中记录："试运行已跳过（集群发现不可用）"
      │        继续到阶段 6
      │
      └─ 如果因验证错误失败（例如，"admission webhook denied"、
         "resource quota exceeded"、"invalid value"）：
         └─ 记录错误，继续到阶段 6

   └─ 如果因解析错误失败（例如，"error converting YAML to JSON"、
      "yaml: line X: mapping values are not allowed"）：
      └─ 记录错误，跳过客户端试运行（会出现相同错误）
         在报告中记录："试运行被 YAML 语法错误阻止 - 首先修复语法"
         继续到阶段 6
```

**注意：** 早期阶段（yamllint、kubeconform）的解析错误也会导致试运行失败。不要尝试将客户端试运行作为解析错误的回退 - 它会产生相同的错误。必须先修复解析错误，然后才能进行试运行验证。

**服务器端试运行捕获：**
- 准入控制器拒绝
- 策略违规（PSP、OPA、Kyverno 等）
- 资源配额违规
- 缺少命名空间
- 无效的 ConfigMap/Secret 引用
- Webhook 验证

**客户端试运行使用 `--validate=false` 捕获（回退，命令成功时）：**
- YAML/JSON 转换和请求构造问题
- `kubectl` 是否可以在客户端模式下处理和提交配置形状
- **注意：** `--validate=false` 禁用模式/类型/必需字段验证，仍然不会捕获准入控制器或策略问题。

**在报告中记录使用了哪种模式：**
- 如果是服务器端："执行了完整的集群验证"
- 如果是客户端使用 `--validate=false`："有限的仅解析验证（无集群访问）- 未检查模式和准入策略"
- 如果跳过："试运行已跳过 - kubectl 不可用"
- 如果在客户端回退尝试后跳过："试运行已跳过（集群发现不可用）"

**对于现有资源的更新：**
```bash
kubectl diff -f "$TARGET_FILE"
```
这显示将要更改的内容，帮助捕获意外的修改。

### 阶段 6：生成详细验证报告（仅报告）

完成所有验证阶段后，生成综合报告。**这是一个仅报告的阶段。**

**永远不要执行以下任何操作：**
- 不要使用 Edit 工具修改文件
- 不要使用 AskUserQuestion 提供修复
- 不要提示用户询问他们是否要应用修复
- 不要修改任何 YAML 文件

**始终执行以下操作：**
- 生成综合验证报告
- 仅将 before/after 代码块显示为**建议**
- 让用户在查看报告后决定做什么
- 以用户手动执行的"后续步骤"结束

1. **以表格格式汇总所有发现的问题**：

   ```
   | 严重程度 | 阶段 | 位置 | 问题 | 建议修复 |
   |----------|------|------|------|----------|
   | 错误 | 语法 | file.yaml:5 | 缩进错误 | 使用 2 个空格 |
   | 错误 | 模式 | file.yaml:21 | 类型错误 | 更改为整数 |
   | 警告 | 最佳实践 | file.yaml:30 | 缺少标签 | 添加应用标签 |
   ```

2. **按严重程度分类：**
   - **错误**（必须修复）：语法错误、缺少必需字段、试运行失败
   - **警告**（应该修复）：样式问题、最佳实践违规
   - **信息**（可选）：改进建议

3. **为每个问题显示 before/after 代码块：**

   对于每个问题，显示明确的 before/after YAML 片段，显示建议的修复：

   ```
   **问题 1：deployment.yaml:21 - 字段类型错误（错误）**

   当前：
   ```yaml
           - containerPort: "80"
   ```

   建议修复：
   ```yaml
           - containerPort: 80
   ```

   **原因：** containerPort 必须是整数，不是字符串。Kubernetes 将拒绝字符串值。
   参考：请参阅 k8s_best_practices.md "无效值" 部分。
   ```

4. **提供验证摘要：**

   ```
   ## 验证报告摘要

   文件：deployment.yaml
   分析的资源：3（Deployment、Service、Certificate）

   | 阶段 | 状态 | 发现的问题 |
   |------|------|------------|
   | YAML 语法 | ❌ 失败 | 2 个错误 |
   | CRD 检测 | ✅ 通过 | 检测到 1 个 CRD（Certificate） |
   | 模式验证 | ❌ 失败 | 1 个错误 |
   | 试运行 | ❌ 失败 | 1 个错误 |

   总问题数：4 个错误，2 个警告

   ## 详细发现

   [如上所示列出每个问题及其 before/after 代码块]

   ## 后续步骤

   1. 修复上面列出的 4 个错误（没有这些部署将失败）
   2. 考虑解决 2 个警告以符合最佳实践
   3. 修复后重新运行验证以确认解决
   ```

5. **不要修改文件** - 这仅是一个报告工具
   - 清晰地呈现所有发现
   - 让用户决定应用哪些修复
   - 用户可以在查看报告后请求修复

## 目标阶段门（可重复）

使用此表使阶段决策具有确定性：

| 阶段 | 必需 | 命令 | 通过/失败标准 | 回退 |
|------|------|------|---------------|------|
| 0 资源计数 | 是 | `python3 "$SKILL_DIR/scripts/count_yaml_documents.py" "$TARGET_FILE"` | 通过当计数输出产生且 `documents` 已记录。 | 使用 AWK 估算器并标记 `estimated`。 |
| 1 工具检查 | 是 | `bash "$SKILL_DIR/scripts/setup_tools.sh"` | 通过当命令运行且已知工具可用性。 | 使用可用工具继续并记录跳过。 |
| 2 YAML 语法 | 如果 `yamllint` 可用 | `yamllint -c "$SKILL_DIR/assets/.yamllint" "$TARGET_FILE"` | 退出码 `0` 时通过；检查错误时失败。 | 如果缺少二进制文件，跳过并说明明确原因。 |
| 3 CRD 检测 | 如果 `python3` 可用 | `bash "$SKILL_DIR/scripts/detect_crd_wrapper.sh" "$TARGET_FILE"` | 当 JSON 输出包含 `summary` 时通过。 | 跳过 CRD 提取并依赖 kubeconform 线索。 |
| 4 模式 | 如果 `kubeconform` 可用 | 阶段 4 中的 kubeconform 命令 | 当 kubeconform 报告有效资源时通过。 | 如果缺少二进制文件，跳过并记录为覆盖缺口。 |
| 5 试运行 | 如果 `kubectl` 可用 | `kubectl apply --dry-run=server -f "$TARGET_FILE"` | 成功的服务器试运行时通过。 | 尝试仅解析客户端回退使用 `--dry-run=client --validate=false`；如果仍然失败，标记阶段跳过。 |
| 6 报告 | 是 | 报告生成 | 提供摘要 + 每个问题片段 + 后续步骤时通过。 | 无回退；此阶段是强制性的。 |

## 回退矩阵

| 约束 | 操作 | 报告语言 |
|-----------|--------|-----------------|
| `python3` 不可用 | 跳过 `count_yaml_documents.py` 和 CRD 解析器脚本。仅使用 AWK 计数。 | `Python 运行时不可用；CRD 解析器跳过，资源计数是估算的。` |
| `yamllint` 不可用 | 跳过阶段 2；如果可用，继续使用模式/试运行阶段。 | `YAML 检查跳过，因为 yamllint 未安装。` |
| `kubeconform` 不可用 | 跳过阶段 4；仅运行检查和试运行。 | `模式验证跳过，因为 kubeconform 未安装。` |
| `kubectl` 不可用 | 完全跳过阶段 5。 | `试运行跳过，因为 kubectl 未安装。` |
| 无集群连接性 | 首先运行服务器端，然后尝试仅解析客户端回退使用 `--dry-run=client --validate=false`；如果仍然失败，跳过试运行并继续。 | `由于集群访问，服务器端试运行不可用；尝试了仅解析客户端试运行（模式检查禁用）。` |
| 客户端试运行仍然需要发现 | 将试运行视为不可用并依赖检查 + 模式阶段。 | `试运行跳过（集群发现不可用）；使用检查和模式结果。` |
| 外部文档不可用 | 继续本地验证并说明文档缺口。 | `由于工具/网络限制，CRD 文档查找推迟。` |

## 最佳实践参考

有关详细的 Kubernetes YAML 最佳实践，加载参考：
```
Read "$SKILL_DIR/references/k8s_best_practices.md"
```

此参考包括：
- 元数据和标签约定
- 资源限制和请求
- 安全上下文指南
- 探针配置
- 常见验证问题和修复

**何时加载（在以下情况下始终加载）：**
- 模式验证因类型错误失败（例如，string vs integer，无效值）
- 模式验证报告缺少必需字段
- kubeconform 报告无效字段值或未知字段
- 试运行因与资源、探针或安全相关的验证错误而失败
- 解释为什么需要修复时（提供最佳实践的上下文）

## 详细验证工作流程参考

有关深入的工作流程详细信息和错误处理策略，加载参考：
```
Read "$SKILL_DIR/references/validation_workflow.md"
```

此参考包括：
- 每个工具的详细命令选项
- 错误处理策略
- 多资源文件处理
- 完整的工作流程图
- 故障排除指南

**何时加载（在以下情况下始终加载）：**
- 文件包含 3 个或更多资源（多文档 YAML）
- 验证产生您以前未见过的错误或无法立即诊断的错误
- 需要了解调试的完整工作流程
- 错误跨越多个验证阶段

## 使用多个资源

当 YAML 文件包含多个资源（由 `---` 分隔）时：

1. **首先验证整个文件**使用 yamllint 和 kubeconform
2. **如果发生错误，识别哪个资源**通过检查行号确定问题
3. **对于试运行**，文件作为一个单元进行测试（Kubernetes 按顺序处理）
4. **按资源跟踪问题**在向用户呈现发现时

### 部分解析行为

当多文档 YAML 文件有一些有效和一些无效的文档时：

**预期行为：**
- CRD 检测脚本（`detect_crd.py`）将解析有效文档并跳过无效文档
- kubeconform 将验证它可以解析的资源并报告不可解析资源的错误
- 验证报告应清楚地显示哪些文档已解析，哪些失败

**示例场景：**
包含 3 个文档的文件，其中文档 1 有语法错误：
- 文档 1（Deployment）：第 8 行语法错误
- 文档 2（Service）：有效
- 文档 3（Certificate CRD）：有效

**预期输出：**
- CRD 检测：从文档 3 中找到 Certificate CRD
- kubeconform：报告文档 1 的错误，验证文档 2 和 3
- 报告：显示文档 1 的语法错误，文档 2 和 3 的验证结果

**在您的报告中：**
```
| 文档 | 资源 | 解析 | 验证 |
|----------|----------|---------|------------|
| 1 | Deployment | ❌ 语法错误（第 8 行） | 跳过 |
| 2 | Service | ✅ 已解析 | ✅ 有效 |
| 3 | Certificate | ✅ 已解析 | ✅ 有效 |
```

**行号引用样式：**
- **始终使用文件绝对行号**（相对于整个文件开始的行号）
- 这匹配 yamllint、kubeconform 和 kubectl 报告的内容
- 示例：如果文件有 3 个文档且错误在从第 35 行开始的文档 2 中，报告为"第 42 行"（文件中的绝对行），而不是"第 7 行"（相对于文档开始）
- 这种一致性使用户可以轻松地在编辑器中直接导航到错误

这确保即使某些文档有问题，用户也能获得最大的验证反馈。

## 错误处理策略

### 工具不可用
- 运行 `bash "$SKILL_DIR/scripts/setup_tools.sh"` 检查可用性
- 提供安装说明
- 跳过可选阶段但记录跳过的内容
- 使用可用工具继续

### 集群访问问题
- 尝试仅解析客户端试运行使用 `--dry-run=client --validate=false`
- 将此回退视为仅传输/解析信号（`--validate=false` 禁用模式/类型/必需字段检查）
- 如果客户端试运行仍然因 API 发现/openapi 错误而失败，跳过试运行并依赖检查/模式阶段
- 在验证报告中记录限制

### 未找到 CRD 文档
- 记录文档查找失败
- 尝试使用 kubeconform CRD 模式进行验证
- 建议手动 CRD 检查：
  ```bash
  kubectl get crd <crd-name>.group -o yaml
  kubectl explain <kind>
  ```

### 验证阶段失败
- 即使一个阶段失败也继续到下一个阶段
- 在呈现给用户之前收集所有错误
- 优先修复早期阶段错误

## 沟通指南

呈现验证结果时：

1. **清晰简洁**地说明发现的内容
2. **解释为什么问题很重要**（例如，"这将导致 Pod 创建失败"）
3. **在相关时从最佳实践提供上下文**
4. **对相关问题进行分组**（例如，所有缺少的标签问题一起）
5. **对所有问题使用 file:line 引用**
6. **显示修复复杂度** - 在问题标题中包含复杂度指示器：
   - **[简单]**：单行修复，如缩进、拼写错误或值更改
   - **[中等]**：多行更改或添加缺少的字段/部分
   - **[复杂]**：逻辑更改、重构或影响多个资源的更改

   问题标题中的示例格式：
   ```
   **问题 1：deployment.yaml:8 - 缩进错误（错误）[简单]**
   **问题 2：deployment.yaml:15-25 - 缺少安全上下文（警告）[中等]**
   **问题 3：deployment.yaml - 与 Service 的选择器不匹配（错误）[复杂]**
   ```
7. **始终提供综合报告**包括：
   - 按阶段的问题汇总表
   - 每个问题的 before/after 代码块
   - 错误和警告的总数
   - 用户的明确后续步骤
8. **永远不要提供应用修复** - 这严格是一个报告工具
   - 不要问"您想让我修复这个吗？"
   - 不要使用 AskUserQuestion 进行修复确认
   - 呈现报告并让用户采取行动

## 性能优化

### 并行工具执行

为了提高验证速度，某些阶段可以并行执行：

**可以并行运行（无依赖）：**
- `yamllint`（阶段 2）和 `detect_crd_wrapper.sh`（阶段 3）可以同时运行
- 两个工具独立操作输入文件
- 进入模式验证之前需要两者的结果

**示例并行执行：**
```
# 并行运行这些（使用 & 和 wait，或并行工具调用）：
yamllint -c "$SKILL_DIR/assets/.yamllint" "$TARGET_FILE"
bash "$SKILL_DIR/scripts/detect_crd_wrapper.sh" "$TARGET_FILE"
```

**必须顺序运行：**
- 阶段 0（资源计数检查）→ 在所有其他阶段之前
- 阶段 1（工具检查）→ 在使用任何工具之前
- 阶段 4（模式验证）→ 在 CRD 检测之后（需要 CRD 信息作为上下文）
- 阶段 5（试运行）→ 在模式验证之后
- 阶段 6（报告）→ 在所有验证阶段完成后

**何时并行化：**
- 包含 5 个以上资源的文件最受益于并行执行
- 对于小文件（1-2 个资源），顺序执行即可

## 版本意识

始终考虑 Kubernetes 版本兼容性：
- 检查已弃用的 API（例如，`extensions/v1beta1` → `apps/v1`）
- 对于 CRD，确保 apiVersion 与集群中的匹配
- 使用 `kubectl api-versions` 列出集群中可用的 API 版本
- 在可用时参考版本特定的文档

## 测试覆盖指南

`test/` 目录包含用于执行所有验证路径的示例文件。使用这些来验证技能行为。

### 测试文件

| 测试文件 | 用途 | 预期行为 |
|-----------|---------|-------------------|
| `deployment-test.yaml` | 有效的标准 K8s 资源 | 所有阶段通过，无错误 |
| `certificate-crd-test.yaml` | 有效的 CRD 资源 | 检测到 CRD，执行 Context7 查找，无错误 |
| `comprehensive-test.yaml` | 有意 YAML 语法错误的多资源 | 检测到语法错误，部分解析有效，找到 CRD |
| `schema-errors-test.yaml` | 有意模式类型错误的有效 YAML | yamllint 通过；kubeconform 因 2 个 JSON 路径错误（replicas、containerPort）而失败 |

### 要测试的验证路径

1. **快乐路径（全部有效）**
   - 文件：`deployment-test.yaml`
   - 预期：所有阶段通过，报告显示"0 个错误，0 个警告"
   - 命令：
```bash
cd "$SKILL_DIR"
python3 scripts/count_yaml_documents.py test/deployment-test.yaml
yamllint -c assets/.yamllint test/deployment-test.yaml
bash scripts/detect_crd_wrapper.sh test/deployment-test.yaml
kubeconform \
  -schema-location default \
  -schema-location 'https://raw.githubusercontent.com/datreeio/CRDs-catalog/main/{{.Group}}/{{.ResourceKind}}_{{.ResourceAPIVersion}}.json' \
  -strict -ignore-missing-schemas -summary -verbose \
  test/deployment-test.yaml
kubectl apply --dry-run=server -f test/deployment-test.yaml
```

2. **CRD 检测路径**
   - 文件：`certificate-crd-test.yaml`
   - 预期：检测到 CRD，使用 `mcp__context7__resolve-library-id` 和 `mcp__context7__query-docs`
   - 命令：
```bash
cd "$SKILL_DIR"
python3 scripts/count_yaml_documents.py test/certificate-crd-test.yaml
bash scripts/detect_crd_wrapper.sh test/certificate-crd-test.yaml
kubeconform \
  -schema-location default \
  -schema-location 'https://raw.githubusercontent.com/datreeio/CRDs-catalog/main/{{.Group}}/{{.ResourceKind}}_{{.ResourceAPIVersion}}.json' \
  -strict -ignore-missing-schemas -summary -verbose \
  test/certificate-crd-test.yaml
```

3. **语法错误路径**
   - 文件：`comprehensive-test.yaml`
   - 预期：yamllint 捕获错误，kubeconform 报告部分验证，试运行被阻止
   - 命令：
```bash
cd "$SKILL_DIR"
python3 scripts/count_yaml_documents.py test/comprehensive-test.yaml
yamllint -c assets/.yamllint test/comprehensive-test.yaml
bash scripts/detect_crd_wrapper.sh test/comprehensive-test.yaml
kubeconform \
  -schema-location default \
  -schema-location 'https://raw.githubusercontent.com/datreeio/CRDs-catalog/main/{{.Group}}/{{.ResourceKind}}_{{.ResourceAPIVersion}}.json' \
  -strict -ignore-missing-schemas -summary -verbose \
  test/comprehensive-test.yaml
kubectl apply --dry-run=server -f test/comprehensive-test.yaml
```

4. **多资源部分解析**
   - 文件：`comprehensive-test.yaml`（有 3 个资源，1 个有语法错误）
   - 预期：验证 2/3 资源，报告文档 1 的解析错误
   - 命令：
```bash
cd "$SKILL_DIR"
python3 scripts/count_yaml_documents.py test/comprehensive-test.yaml
bash scripts/detect_crd_wrapper.sh test/comprehensive-test.yaml
```

5. **模式验证错误路径（类型不匹配）**
   - 文件：`schema-errors-test.yaml`
   - 预期：yamllint 通过（有效 YAML），kubeconform 因 2 个 JSON 路径模式错误而失败
   - 注意：kubeconform 报告 JSON 路径，不是行号 —— 在 YAML 中手动定位字段
   - 命令：
```bash
cd "$SKILL_DIR"
python3 scripts/count_yaml_documents.py test/schema-errors-test.yaml
yamllint -c assets/.yamllint test/schema-errors-test.yaml
bash scripts/detect_crd_wrapper.sh test/schema-errors-test.yaml
kubeconform \
  -schema-location default \
  -schema-location 'https://raw.githubusercontent.com/datreeio/CRDs-catalog/main/{{.Group}}/{{.ResourceKind}}_{{.ResourceAPIVersion}}.json' \
  -strict -ignore-missing-schemas -summary -verbose \
  test/schema-errors-test.yaml
```

6. **无集群访问路径**
   - 任何没有 kubectl 集群配置的有效文件
   - 预期：服务器端试运行失败；尝试仅解析客户端回退（无模式保证），如果 API 发现不可用，可能仍然失败
   - 命令：
```bash
cd "$SKILL_DIR"
KUBECONFIG=/tmp/nonexistent-kubeconfig kubectl apply --dry-run=server -f test/deployment-test.yaml
KUBECONFIG=/tmp/nonexistent-kubeconfig kubectl apply --dry-run=client --validate=false -f test/deployment-test.yaml
```

7. **缺少工具路径**
   - 通过暂时从 PATH 中删除工具来测试
   - 预期：setup_tools.sh 报告缺少的工具并打印安装说明，验证继续使用可用工具
   - 命令：
```bash
cd "$SKILL_DIR"
PATH="/usr/bin:/bin" bash scripts/setup_tools.sh
```

### 创建新的测试文件

添加测试文件时：
1. 描述性地命名文件：`<scenario>-test.yaml`
2. 在文件顶部的注释中记录预期行为
3. 为错误路径测试包含故意错误
4. 测试标准 K8s 资源和 CRD

### 预期报告结构

对于任何验证，报告应包括：
- [ ] 按严重程度的问题汇总表
- [ ] 阶段状态表（通过/失败/跳过）
- [ ] 文档解析表（用于多资源文件）
- [ ] 每个问题的 before/after 代码块
- [ ] 修复复杂度指示器（[简单]、[中等]、[复杂]）
- [ ] 文件绝对行号
- [ ] "后续步骤"部分

## 完成标准

仅当所有条件都为真时，验证才算完成：
- 阶段门已按顺序评估，每个跳过的阶段都包含原因。
- 资源计数来自 `count_yaml_documents.py`（或记录的 AWK 回退）。
- CRD 查找使用 `mcp__context7__resolve-library-id` + `mcp__context7__query-docs`，仅在需要时使用 `web.search_query` 回退。
- 保留了仅报告边界（无编辑，无修复应用提示）。
- 输出包括运行的确切命令、按严重程度的发现和手动后续步骤。

## 资源

### scripts/

**detect_crd_wrapper.sh**
- 处理 Python 依赖管理的包装脚本
- 如果 PyYAML 不可用，自动创建临时 venv
- 调用 detect_crd.py 解析 YAML 文件
- 用法：`bash "$SKILL_DIR/scripts/detect_crd_wrapper.sh" "$TARGET_FILE"`

**detect_crd.py**
- 解析 YAML 文件以识别自定义资源定义
- 提取 kind、apiVersion、group 和 version 信息
- 输出 JSON 用于程序化 processing
- 需要 PyYAML（由包装脚本自动处理）
- 可以直接调用：`python3 "$SKILL_DIR/scripts/detect_crd.py" "$TARGET_FILE"`

**count_yaml_documents.py**
- 确定性地计数多文档文件中的非空 YAML 文档
- 返回包含文档计数和分隔符的 JSON
- 在阶段 1 之前使用以决定是否加载深度工作流程参考
- 用法：`python3 "$SKILL_DIR/scripts/count_yaml_documents.py" "$TARGET_FILE"`

**setup_tools.sh**
- 检查必需的验证工具
- 为缺少的工具提供安装说明
- 验证已安装工具的版本
- 用法：`bash "$SKILL_DIR/scripts/setup_tools.sh"`

### references/

**k8s_best_practices.md**
- Kubernetes YAML 最佳实践综合指南
- 涵盖元数据、标签、资源限制、安全上下文
- 常见验证问题及修复方法
- 在提供验证错误上下文时加载

**validation_workflow.md**
- 所有阶段的详细验证工作流程
- 命令选项和配置
- 错误处理策略
- 完整工作流程图
- 为复杂验证场景加载

### assets/

**.yamllint**
- 为 Kubernetes YAML 预配置的 yamllint 规则
- 遵循 Kubernetes 约定（2 空格缩进、行长度等）
- 可以按项目自定义
- 用法：`yamllint -c "$SKILL_DIR/assets/.yamllint" "$TARGET_FILE"`
