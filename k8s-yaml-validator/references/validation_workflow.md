# Kubernetes YAML 验证工作流

本文档概述了 Kubernetes YAML 资源的全面验证工作流。

## 验证阶段

### 阶段 0：资源计数（确定性）

**目的：** 在运行验证器之前统计非空 YAML 文档数量。

**命令：**
```bash
python3 scripts/count_yaml_documents.py <file.yaml>
```

**当 Python 不可用时回退（估计计数）：**
```bash
awk 'BEGIN{d=0;seen=0} /^[[:space:]]*---[[:space:]]*$/ {if(seen){d++;seen=0}; next} /^[[:space:]]*#/ {next} NF{seen=1} END{if(seen)d++; print d}' <file.yaml>
```

### 阶段 1：工具检查

**目的：** 确定在当前环境中可以运行哪些验证阶段。

**命令：**
```bash
bash scripts/setup_tools.sh
```

如果缺少必需的工具，继续使用可用工具并报告跳过的阶段。

### 阶段 2：YAML 语法验证（yamllint）

**目的：** 在 Kubernetes 特定验证之前捕获 YAML 语法错误和样式问题。

**命令：**
```bash
yamllint -c assets/.yamllint <file.yaml>
```

**检测到的常见问题：**
- 缩进错误（制表符 vs 空格）
- 行长度违规
- 尾随空格
- 缺少文档起始标记
- 重复键
- 语法错误

阶段 3（CRD 检测和文档查找）在下面的专门部分中介绍。

### 阶段 4：Kubernetes 模式验证（kubeconform）

**目的：** 针对 Kubernetes 模式验证并检测结构问题。

**基本命令：**
```bash
kubeconform -summary <file.yaml>
```

**支持 CRD（推荐）：**
```bash
kubeconform \
  -schema-location default \
  -schema-location 'https://raw.githubusercontent.com/datreeio/CRDs-catalog/main/{{.Group}}/{{.ResourceKind}}_{{.ResourceAPIVersion}}.json' \
  -strict \
  -ignore-missing-schemas \
  -summary \
  -verbose \
  <file.yaml>
```

**选项：**
- `-strict`：拒绝具有未知字段的资源（捕获拼写错误 - 生产环境推荐）
- `-ignore-missing-schemas`：跳过对没有可用模式的 CRD 的验证
- `-kubernetes-version <version>`：针对特定 K8s 版本进行验证（例如，1.30.0）
- `-output json`：以 JSON 格式输出结果

**检测到的常见问题：**
- 无效的 apiVersion
- 缺少必填字段
- 无效的字段类型
- 未知字段（在严格模式下）
- 无效的枚举值

### 阶段 5：集群 Dry-Run（kubectl）

**目的：** 针对实际集群配置、准入控制器和策略进行验证。

**客户端 Dry Run：**
```bash
kubectl apply --dry-run=client --validate=false -f <file.yaml>
```
- 当服务器端 dry-run 不可用时尽力回退
- 如果 API 发现不可用（例如，没有可到达的集群）可能仍然失败
- 不捕获准入控制器或策略问题

**服务器端 Dry Run：**
```bash
kubectl apply --dry-run=server -f <file.yaml>
```
- 包括准入控制器的完整验证
- 针对集群特定约束进行验证
- 需要集群访问
- 捕获以下问题：
  - 资源配额违规
  - 策略违规（PSP、OPA、Kyverno）
  - 准入 Webhook 拒绝
  - 命名空间存在
  - ConfigMap/Secret 引用

**Diff 模式（用于更新）：**
```bash
kubectl diff -f <file.yaml>
```
显示如果应用到集群会发生什么变化。

## CRD 检测和文档查找（阶段 3）

### 步骤 1：检测 CRD

使用包装脚本（自动处理缺少 PyYAML 的情况）：
```bash
bash scripts/detect_crd_wrapper.sh <file.yaml>
```

输出示例：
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
  "parseErrors": [],
  "summary": {
    "totalDocuments": 1,
    "parsedSuccessfully": 1,
    "parseErrors": 0,
    "crdsDetected": 1
  }
}
```

### 步骤 2：查找 CRD 文档

对于每个检测到的 CRD：

1. **使用 context7 MCP（首选）：**
   - 解析库 ID：使用 CRD 组/项目名称调用 `mcp__context7__resolve-library-id`
   - 获取文档：使用库 ID 调用 `mcp__context7__query-docs`
   - 重点关注特定版本（如果可用）

2. **回退到网络搜索：**
   - 搜索查询：`"<kind>" "<group>" kubernetes CRD "<version>" documentation`
   - 示例：`"Certificate" "cert-manager.io" kubernetes CRD "v1" documentation`
   - 查找官方文档站点
   - 检查 API 参考和示例

### 步骤 3：针对 CRD 模式验证

找到文档后：
- 检查 spec 中的必填字段
- 验证字段类型和格式
- 验证枚举值
- 检查版本特定更改

## 完整验证工作流

```
┌─────────────────────────────────────────────────────────────┐
│ 0. 文档计数                                          │
│    运行: python3 scripts/count_yaml_documents.py <file.yaml> │
│    记录: 文档 + 分隔符                                       │
└─────────────────────────────────────────────────────────────┘
                           ↓
┌─────────────────────────────────────────────────────────────┐
│ 1. 工具检查                                          │
│    运行: bash scripts/setup_tools.sh                         │
│    使用可用工具继续                                    │
└─────────────────────────────────────────────────────────────┘
                           ↓
┌─────────────────────────────────────────────────────────────┐
│ 2. YAML 语法检查                                     │
│    运行: yamllint -c assets/.yamllint <file.yaml>            │
│    修复: 缩进、尾随空格、语法错误                      │
└─────────────────────────────────────────────────────────────┘
                           ↓
┌─────────────────────────────────────────────────────────────┐
│ 3. 检测 CRD                                          │
│    运行: bash scripts/detect_crd_wrapper.sh <file.yaml>      │
│    解析: 提取 kind、apiVersion、group                        │
└─────────────────────────────────────────────────────────────┘
                           ↓
                    ┌──────┴──────┐
                    │             │
                [CRD?]          [标准资源]
                    │             │
                    ↓             ↓
     ┌──────────────────────┐    │
     │ 4a. 查找 CRD 文档    │    │
     │    - context7 MCP     │    │
     │    - 网络搜索         │    │
     │    - 版本感知         │    │
     └──────────────────────┘    │
                    │             │
                    └──────┬──────┘
                           ↓
┌─────────────────────────────────────────────────────────────┐
│ 4. 模式验证                                          │
│    运行: kubeconform -summary <file.yaml>                    │
│    修复: 必填字段、类型、未知字段                    │
└─────────────────────────────────────────────────────────────┘
                           ↓
┌─────────────────────────────────────────────────────────────┐
│ 5. Dry-Run（如果集群可用）                          │
│    运行: kubectl apply --dry-run=server -f <file.yaml>       │
│    修复: 准入问题、配额、策略                          │
└─────────────────────────────────────────────────────────────┘
                           ↓
┌─────────────────────────────────────────────────────────────┐
│ 6. 生成验证报告                                      │
│    - 以表格格式汇总所有问题                           │
│    - 为每个问题显示前后代码块                         │
│    - 不要修改文件 - 仅报告                            │
└─────────────────────────────────────────────────────────────┘
```

## 错误处理

### 未找到工具
- 运行 `scripts/setup_tools.sh` 检查工具可用性
- 提供安装说明
- 如果缺少工具，跳过可选验证阶段

### 集群不可用
- 跳过服务器端 dry-run
- 尝试使用 `--dry-run=client --validate=false` 进行客户端 dry-run
- 如果客户端由于发现/openapi 错误仍然失败，跳过 dry-run 并依赖 kubeconform
- 警告用户 dry-run 覆盖范围有限或不可用

### 未找到 CRD 文档
- 记录找不到 CRD 文档
- 尝试使用 kubeconform CRD 模式进行验证
- 建议在集群中检查 CRD 定义：
  ```bash
  kubectl get crd <crd-name> -o yaml
  ```

### 单个文件中的多个资源
- 单独验证每个资源
- 跟踪哪个资源有问题
- 提供错误位置的行号

## 验证最佳实践

1. **始终按顺序验证：** 计数 → 工具检查 → 语法 → CRD 检测 → 模式 → dry-run
2. **收集所有问题：** 不要在第一个错误处停止 - 在报告前收集所有内容
3. **对于 CRD：** 始终先查找文档
4. **版本感知：** 检查 K8s 版本兼容性
5. **用集群测试：** 服务器端 dry-run 最可靠
6. **显示前后：** 显示代码块显示建议的修复
7. **提供上下文：** 解释每个问题的含义以及为什么需要修复
8. **仅报告：** 不要修改文件 - 让用户决定应用哪些修复
9. **加载最佳实践参考：** 当出现模式错误时，加载 k8s_best_practices.md 获取上下文

## 创建验证报告

生成包含所有发现的综合验证报告。不要修改文件。

### 报告组件

1. **带问题计数的标题**
   ```
   ## 验证报告 - 发现 7 个问题（4 个错误，3 个警告）
   ```

2. **问题摘要表**
   ```
   | 严重级别 | 阶段 | 位置 | 问题 | 建议修复 |
   |----------|------|------|------|----------|
   | 错误 | 语法 | file.yaml:8 | 缩进错误 | 使用 2 个空格 |
   | 错误 | 模式 | file.yaml:21 | 类型错误 | 更改为整数 |
   | 警告 | 最佳实践 | file.yaml:30 | 缺少标签 | 添加 app 标签 |
   ```

3. **详细发现**（每个问题）
   - 文件：行引用
   - 当前代码块
   - 建议修复代码块
   - 解释为什么重要

4. **按阶段的验证状态**
   - 显示哪些阶段通过/失败
   - 注意是否有任何阶段被跳过（例如，没有集群访问）

5. **下一步**
   - 列出在部署前必须修复的错误
   - 列出需要考虑的警告最佳实践
   - 建议在修复后重新运行验证

### 报告格式示例

```
## 验证报告 - 发现 7 个问题

文件：deployment.yaml
分析的资源：3（Deployment、Service、Certificate）

| 阶段 | 状态 | 问题 |
|-------|--------|--------|
| YAML 语法 | ❌ 失败 | 2 个错误 |
| CRD 检测 | ✅ 通过 | 发现 1 个 CRD |
| 模式验证 | ❌ 失败 | 2 个错误 |
| Dry-Run | ❌ 失败 | 1 个错误 |

### 问题 1：deployment.yaml:8 - 缩进错误（错误）

当前：
```yaml
    labels:
```

建议修复：
```yaml
  labels:
```

**原因：** Kubernetes YAML 需要 2 空格缩进。

### 问题 2：deployment.yaml:21 - 字段类型错误（错误）

当前：
```yaml
        - containerPort: "80"
```

建议修复：
```yaml
        - containerPort: 80
```

**原因：** containerPort 必须是整数，而不是字符串。

[... 更多问题 ...]

## 下一步

1. 修复上面列出的 4 个错误（没有这些部署将失败）
2. 考虑解决 3 个警告以符合最佳实践
3. 重新运行验证以确认所有问题已解决
```

### 报告最佳实践

- **具体：** 列出每个问题的确切位置
- **显示当前和建议的：** 始终显示前后代码块
- **解释影响：** 帮助用户理解为什么每个问题重要
- **按文件分组：** 当涉及多个文件时
- **按严重级别排序：** 先错误，然后警告，然后信息
- **提供文件引用：** 始终包含 file:line 用于可追溯性
- **清晰的下一步：** 准确告诉用户该做什么
