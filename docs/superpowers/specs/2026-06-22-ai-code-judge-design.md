# AI Code Judge — 设计规格说明

> 一个专门验收 AI 生成代码的 Skill + MCP Server 组合。
> 输入需求文档和代码变更（PR 或本地 diff），输出结构化验收报告：需求覆盖率、风险代码、测试缺口、接口一致性。

**状态:** 设计中  
**创建:** 2026-06-22  
**目标平台:** Claude Code（主）、Codex、Cursor、VS Code Copilot、Continue.dev  
**技术栈:** Python 3.11+ / FastMCP / 各平台 Skill Markdown

---

## 1. 产品定位

### 1.1 一句话

> AI 生成代码之后的质量闸门——专门检查 AI 写的代码是否真的能上线。

### 1.2 核心问题

AI 编程工具能快速生成代码，但开发者真正的痛苦是验证这些代码：
- 是否满足需求？
- 是否有隐藏 bug？
- 是否缺少测试？
- 接口是否与文档一致？

### 1.3 与已有工具的差异化

| 维度 | 普通 AI Chat | GitHub Copilot Code Review | AI Code Judge |
|------|:-----------:|:--------------------------:|:------------:|
| 需求对照 | 靠用户自己问 | ❌ 不做 | ✅ 自动逐条对照 |
| 风险规则库 | 依赖 prompt | ❌ 无 | ✅ 内置规则引擎 |
| 测试缺口 | 泛泛而谈 | ❌ 不检查 | ✅ 方法级覆盖对比 |
| 接口一致性 | 手动比对 | ❌ 无 | ✅ 代码 vs 文档 diff |
| 结构化报告 | 自由文本 | GitHub 评论 | ✅ 固定分级报告 |

---

## 2. 架构设计

### 2.1 整体架构

```
┌─────────────────────────────────────────┐
│           各平台 Skill 层                 │
│   /ai-code-judge (Claude Code)          │
│   交互引导 · 编排调用 · 格式化报告         │
└──────────────┬──────────────────────────┘
               │ MCP 协议
┌──────────────▼──────────────────────────┐
│        Python MCP Server                 │
│         ai-code-judge-server             │
│                                          │
│  Tools:                                  │
│  ├─ fetch_diff      输入适配             │
│  ├─ parse_requirements  需求结构化        │
│  ├─ scan_risk_patterns  风险规则引擎      │
│  ├─ check_test_coverage 测试覆盖分析     │
│  └─ compare_api_consistency 接口一致性   │
│                                          │
│  职责：确定性分析（规则匹配、文件扫描）     │
└──────────────────────────────────────────┘
```

**职责边界：**
- **MCP Tools** → 确定性工作：读 diff、跑规则匹配、算覆盖率、检查测试文件是否存在。Python 写死逻辑。
- **Skill 层** → 需要判断的工作：理解需求语义、判断代码是否真满足需求、生成自然语言解释和修复建议。靠 Claude 自身能力。

### 2.2 技术选型理由（Python > Java）

- FastMCP 写 tool 定义是一行装饰器，开发效率远高于 Spring AI MCP
- Python 生态天然适合文本分析（diff 解析、正则/AST、报告模板）
- 分发简单：`uvx ai-code-judge-server` 一行启动，用户无需配 JDK
- MCP 社区 90% 的 server 是 Python，社区认可度高

---

## 3. 项目结构

```
ai-code-judge/
│
├── mcp-server/                       # Python MCP Server（核心）
│   ├── pyproject.toml
│   ├── src/
│   │   └── ai_code_judge/
│   │       ├── __init__.py
│   │       ├── server.py             # FastMCP 入口，注册 5 个 tools
│   │       ├── tools/
│   │       │   ├── __init__.py
│   │       │   ├── fetch_diff.py         # 拉 PR diff / 读本地 git diff
│   │       │   ├── parse_requirements.py # 解析需求文档为结构化列表
│   │       │   ├── scan_risks.py         # 风险模式匹配引擎
│   │       │   ├── check_tests.py        # 测试覆盖率检查
│   │       │   └── compare_apis.py       # 接口一致性校验
│   │       ├── rules/                    # 风险规则库
│   │       │   ├── __init__.py
│   │       │   ├── base.py              # 规则基类
│   │       │   ├── null_safety.py        # 空值安全规则
│   │       │   ├── sql.py               # SQL 相关规则
│   │       │   ├── auth.py              # 认证授权规则
│   │       │   ├── concurrency.py       # 并发安全规则
│   │       │   ├── resource_leak.py     # 资源泄漏规则
│   │       │   └── hardcoded_secret.py  # 硬编码密钥规则
│   │       └── models/
│   │           ├── __init__.py
│   │           ├── diff.py             # Diff 相关数据模型
│   │           ├── requirement.py      # 需求数据模型
│   │           └── report.py           # 报告数据结构
│   └── tests/
│       ├── test_fetch_diff.py
│       ├── test_scan_risks.py
│       ├── test_check_tests.py
│       └── fixtures/                   # 测试用的示例 diff/需求文件
│
├── skills/                            # 各平台 Skill 适配层
│   ├── claude-code/
│   │   └── ai-code-judge.md           # Claude Code slash command
│   ├── codex/
│   │   └── ai-code-judge.md           # Codex custom command
│   └── cursor/
│       └── cursor-rule.txt            # Cursor rule 引用片段
│
└── README.md                          # 项目说明 + 安装配置指南
```

---

## 4. MCP Tool 定义

### 4.1 `fetch_diff` — 获取代码变更

拉取 GitHub PR diff 或读取本地 git diff，统一输出结构化 diff 数据。

**输入：**

```json
{
    "source": "pr | local",
    "pr_url": "string (source=pr 必填)",
    "local_path": "string (source=local 必填，默认 .)",
    "base_branch": "string (source=local 可选，默认 main)",
    "token": "string (私有仓库 PR 可选)"
}
```

**输出：**

```json
{
    "files": [{
        "path": "string",
        "status": "added | modified | deleted",
        "language": "string",
        "changes": { "additions": "int", "deletions": "int" },
        "hunks": [{
            "old_start": "int",
            "new_start": "int",
            "header": "string",
            "lines": [{"type": "context | added | removed", "content": "string"}]
        }]
    }],
    "summary": {
        "total_files": "int",
        "total_additions": "int",
        "total_deletions": "int",
        "languages": ["string"]
    }
}
```

**实现要点：**
- PR 模式：调用 GitHub API `GET /repos/{owner}/{repo}/pulls/{number}` 和 diff endpoint
- 本地模式：执行 `git diff {base_branch}...HEAD` 并用 `unidiff` 库解析
- 语言检测：按文件后缀 + 少量内容特征匹配

---

### 4.2 `parse_requirements` — 需求结构化

将需求文档（Markdown/纯文本/PR Description）解析为可逐条对照的结构化列表，并自动检测歧义。

**输入：**

```json
{
    "source": "file | pr_description | text",
    "file_path": "string (source=file)",
    "text": "string (source=text)",
    "pr_url": "string (source=pr_description)"
}
```

**输出：**

```json
{
    "requirements": [{
        "id": "REQ-1",
        "category": "functional | non-functional | edge-case",
        "summary": "string",
        "detail": "string",
        "acceptance_criteria": ["string"],
        "dependencies": ["REQ-2"],
        "ambiguities": [{
            "term": "string",
            "issue": "string",
            "suggestion": "string"
        }]
    }],
    "summary": {
        "total_requirements": "int",
        "ambiguous_count": "int",
        "missing_edge_cases": ["string"]
    }
}
```

**歧义检测规则（确定性匹配）：**

| 模式 | 触发词 | 标记为 |
|------|--------|--------|
| 模糊时间 | "快速"、"尽快"、"及时" | 缺少具体时限 |
| 模糊阈值 | "多次"、"若干"、"一定次数" | 缺少具体数值 |
| 模糊范围 | "保证安全"、"确保稳定" | 不可测试 |
| 模糊身份 | "用户" 未区分角色 | 缺少权限模型 |
| 隐含状态 | "登录后" 未定义超时 | 缺少 session 语义 |

---

### 4.3 `scan_risk_patterns` — 风险规则引擎

对 diff 中新增/修改的代码行进行风险模式匹配。

**输入：**

```json
{
    "diff_json": "object (fetch_diff 的输出)",
    "language": "java | python | javascript | typescript | go | rust",
    "rules": ["all | null_safety | sql | auth | concurrency | resource_leak | hardcoded_secret"]
}
```

**输出：**

```json
{
    "risks": [{
        "id": "RISK-1",
        "file": "string",
        "line": "int",
        "severity": "high | medium | low",
        "category": "string",
        "title": "string",
        "snippet": "string",
        "explanation": "string",
        "rule": "string",
        "fix_suggestion": "string"
    }],
    "summary": {
        "total_risks": "int",
        "high": "int",
        "medium": "int",
        "low": "int",
        "categories_found": ["string"]
    }
}
```

**风险规则库（第一版内置 ~30 条规则，按语言分配）：**

**语言无关规则（全语言通用）：**
- `HARDCODED_SECRET`: 代码中出现 `password = "..."` / `api_key = "..."` / `token = "sk-..."` 等
- `TODO_FIXME_INCOMPLETE`: diff 中出现 `TODO` / `FIXME` / `HACK` / `XXX` 标记
- `LARGE_TRY_CATCH`: try 块 > 50 行且 catch 只打 log

**Java 专属规则：**
- `NULL_REDIS_RETURN`: `redis.get()` / `redisTemplate.opsForValue().get()` 后直接调用方法未判空
- `NULL_OPTIONAL_GET`: `Optional.get()` 未先 `isPresent()`
- `MISSING_REQUEST_VALIDATION`: Controller 方法参数缺少 `@Valid` / `@NotNull` 等
- `RAW_SQL_CONCAT`: 字符串拼接构造 SQL（应改用参数化查询或 MyBatis `#{}`）
- `CONNECTION_NO_FINALLY`: JDBC/HttpClient 等资源未在 finally 或 try-with-resources 关闭
- `PUBLIC_SENSITIVE_ENDPOINT`: 包含 `delete`/`admin` 的路径未标注权限注解
- `SYNCHRONIZED_ON_REQUEST`: Controller/Service 方法上加 `synchronized`（并发瓶颈信号）

**Python 专属规则：**
- `BARE_EXCEPT`: `except:` 或 `except Exception:` 吞掉所有异常
- `PICKLE_LOAD_UNTRUSTED`: `pickle.load()` 在 Web 请求路径中使用
- `SQL_INJECTION_FSTRING`: f-string 构造 SQL 查询
- `REQUEST_WITHOUT_TIMEOUT`: `requests.get()` 未传 `timeout` 参数
- `MUTABLE_DEFAULT_ARG`: 函数默认参数使用 `[]` 或 `{}`
- `OS_SYSTEM_INJECTION`: `os.system()` 包含用户可控参数

**规则扩展方式：**
- 每条规则是一个类，继承 `BaseRule`，实现 `match(hunk_lines) -> List[Risk]`
- 支持正则模式（简单规则）和 AST 遍历（复杂规则）
- 新增规则只需在 `rules/` 目录下添加一个文件并注册

---

### 4.4 `check_test_coverage` — 测试覆盖分析

对比 diff 中新增/修改的方法与测试目录中已有测试方法，给出覆盖率。

**输入：**

```json
{
    "diff_json": "object (fetch_diff 的输出)",
    "repo_path": "string (仓库根目录)"
}
```

**输出：**

```json
{
    "changed_files": [{
        "file": "string",
        "existing_test": "string | null",
        "test_exists": "bool",
        "added_methods": ["string"],
        "tested_methods": ["string"],
        "untested_methods": ["string"],
        "missing_test_cases": ["string"]
    }],
    "summary": {
        "total_changed_methods": "int",
        "tested_methods": "int",
        "untested_methods": "int",
        "coverage_rate": "float",
        "files_without_tests": "int"
    }
}
```

**实现策略：**
- 从 diff 中提取新增方法名（按语言用简单 AST / 正则匹配 `def xxx(` / `public ... xxx(`）
- 在 `src/test/` 或 `tests/` 目录中按命名约定查找对应测试文件（`{ClassName}Test` / `test_{module}`）
- 在测试文件中 grep 匹配 `test_{method_name}` 或 `{method_name}Should` 等命名模式
- 未匹配到的标为 `untested_methods`

---

### 4.5 `compare_api_consistency` — 接口一致性

对比 Controller 代码中的接口定义与 OpenAPI/Swagger 文档。

**输入：**

```json
{
    "diff_json": "object (fetch_diff 的输出)",
    "api_doc_source": "file | url",
    "api_doc_path": "string",
    "api_doc_url": "string"
}
```

**输出：**

```json
{
    "inconsistencies": [{
        "endpoint": "string",
        "type": "response_mismatch | missing_endpoint | extra_endpoint | missing_error_code | param_mismatch",
        "severity": "high | medium | low",
        "code_returns": {},
        "doc_returns": {},
        "diff": {"code_only": [], "doc_only": []},
        "suggestion": "string"
    }],
    "summary": {
        "endpoints_in_diff": "int",
        "consistent": "int",
        "inconsistent": "int",
        "issues": {}
    }
}
```

---

## 5. Tool 编排流程

```
用户输入
   │
   ├─→ fetch_diff ───────────────→ diff_json ──┬─→ scan_risk_patterns ──→ 风险列表
   │                                           ├─→ check_test_coverage ──→ 覆盖缺口
   │                                           └─→ compare_api_consistency → 接口不一致
   │
   └─→ parse_requirements ──────→ 结构化需求列表
                                        │
                                        │  Skill 层拿到两组数据后：
                                        │  · 需求 ∩ 风险 → 需求覆盖判断
                                        │  · 需求 ∩ 测试缺口 → 缺失测试用例
                                        │  · 全部合并 → 最终验收报告
                                        ▼
                                   最终报告
```

两个入口（PR / 本地）只在 `fetch_diff` 里分叉，其余四个 tool 复用同一逻辑。

---

## 6. 最终输出报告模板

由 Skill 层（Claude）在拿到所有 tool 结果后，按固定模板组织输出：

```markdown
# AI 代码验收报告

## 1. 合并建议

**结论：** [建议合并 / 有条件合并 / 不建议合并]

**原因：**
- [列举核心理由，每条一行]

---

## 2. 需求覆盖检查

| 需求ID | 需求点 | 是否覆盖 | 问题 |
|--------|--------|:--------:|------|
| REQ-1 | ... | ✅ 已覆盖 | - |
| REQ-2 | ... | ⚠️ 部分覆盖 | ... |
| REQ-3 | ... | ❌ 未覆盖 | ... |

**覆盖率：** 5/8 (62.5%)

---

## 3. 风险代码定位

| ID | 严重度 | 文件:行号 | 问题 | 修复建议 |
|----|:------:|-----------|------|----------|
| RISK-1 | 🔴 高 | AuthService.java:83 | Redis 返回值未判空 | 添加 Optional 包裹 |
| RISK-2 | 🟡 中 | LoginController.java:42 | 缺少参数校验 | 添加 @Valid 注解 |

---

## 4. 接口一致性

| 接口 | 类型 | 问题 | 建议 |
|------|------|------|------|
| POST /api/auth/phone-login | 响应字段不一致 | 代码返回 avatar，文档无 | 更新文档 |

---

## 5. 测试缺口

| 文件 | 未测试方法 | 建议补充用例 |
|------|-----------|-------------|
| AuthService.java | resendCode | 验证码过期、重复发送、Redis 异常降级 |
| LoginController.java | phoneLogin | 参数校验失败、Service 异常转换 |

**新增方法测试覆盖率：** 5/12 (42%)

---

## 6. 改进优先级

1. [高] AuthService.java:83 — 修复 NPE 风险
2. [高] 补充 resendCode 的测试用例
3. [中] 更新 OpenAPI 文档中 phone-login 的返回值
4. [中] LoginController 添加参数校验
5. [低] ...

---

*报告由 AI Code Judge 生成 · 仅供参考 · 最终决策请结合人工 Review*
```

---

## 7. 用户交互流程（Claude Code 为例）

### 7.1 用户侧安装

```bash
# 步骤 1：安装 MCP Server
uvx ai-code-judge-server

# 步骤 2：Claude Code 配置 .claude/mcp.json
{
  "mcpServers": {
    "ai-code-judge": {
      "command": "uvx",
      "args": ["ai-code-judge-server"]
    }
  }
}

# 步骤 3：复制 Skill 文件
cp skills/claude-code/ai-code-judge.md .claude/commands/
```

### 7.2 调用体验

```text
用户: /ai-code-judge

Claude: 👋 我是 AI 代码验收官。我会帮你检查这份代码是否能安全合并。

        先告诉我，代码变更在哪？
        A. GitHub PR 链接
        B. 本地仓库的 git diff

用户: B，当前目录

Claude: 好的，再给我需求信息：
        A. 需求文档路径
        B. 直接粘贴需求内容
        C. 从 PR description 提取（仅 PR 模式可用）

用户: A，docs/prd-login.md

Claude: [后台调用 fetch_diff → parse_requirements → scan_risk_patterns
                → check_test_coverage → compare_api_consistency]

        # AI 代码验收报告
        ...
```

---

## 8. 错误处理策略

| 场景 | 处理方式 |
|------|----------|
| PR 链接无效 / 404 | 返回明确错误信息，提示检查链接或 token |
| 本地路径不是 git 仓库 | 返回友好提示，建议切换到 git 仓库目录 |
| 需求文档不存在 | 允许跳过，仅做代码风险扫描（标注"无需求对照"） |
| API 文档文件不存在 | 允许跳过，标注"未做接口一致性检查" |
| diff 为空（无改动） | 返回 "未检测到代码变更" |
| 语言不支持 | 目前支持 Java/Python/JS/TS/Go，其他语言只做语言无关规则扫描 |
| GitHub API 限流 | 返回提示，建议使用 token 或稍后重试 |

**核心原则：部分失败不阻塞整体——能跑几个 tool 就跑几个，缺失的在报告中标注。**

---

## 9. 测试策略

### 9.1 MCP Server 单元测试

- **fetch_diff**: mock GitHub API 响应 / 准备 fixture git repo 验证本地 diff 解析
- **parse_requirements**: 准备多种格式的需求文档（表格/列表/纯文本），验证结构化输出
- **scan_risks**: 为每条规则准备正例和反例 fixture，验证命中率和误报率
- **check_tests**: 准备模拟项目目录（含测试文件），验证方法匹配逻辑
- **compare_apis**: 准备 Java Controller 代码 + OpenAPI yaml fixture

### 9.2 Skill 层验收

- 准备一个真实或模拟的 AI 生成代码 PR（含已知缺陷）
- 用 Skill 完整跑一遍，检查报告是否检出所有预埋问题
- 回归测试：每次改规则后重跑

---

## 10. 分发与版本管理

- **PyPI 发布**: `ai-code-judge-server` 包，`uvx` 一行安装
- **版本号**: 语义化版本 `MAJOR.MINOR.PATCH`
  - MAJOR: tool schema 不兼容变更
  - MINOR: 新增 tool、新增规则类别
  - PATCH: 规则修正、bug fix
- **Skill 文件**: 随仓库分发，用户手动复制到对应目录

---

## 11. 后续扩展方向

| 方向 | 说明 | 优先级 |
|------|------|:------:|
| Requirement Ambiguity Hunter | 扩展 parse_requirements 的歧义检测能力，独立成工具 | P1 |
| 支持更多语言 | Rust、Kotlin、Ruby 风险规则 | P2 |
| 自定义规则 | 用户通过配置文件添加项目专属规则 | P2 |
| API Ghost Hunter | 独立 skill，扫描全仓废弃/重复/不一致接口 | P3 |
| Bug Replay | 从报错日志自动生成复现步骤 | P3 |
| 历史对比 | 对比多次 PR 的验收报告，追踪质量趋势 | P4 |

---

## 12. 技术依赖

```toml
[project]
name = "ai-code-judge-server"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
    "mcp>=1.0.0",       # FastMCP
    "unidiff>=0.7.0",   # Unified diff 解析
    "pyyaml>=6.0",      # OpenAPI YAML 解析
    "httpx>=0.27.0",    # GitHub API 调用
    "tree-sitter>=0.21.0",  # AST 解析（可选，用于复杂规则）
    "tree-sitter-java>=0.21.0",
    "tree-sitter-python>=0.21.0",
]
```

---

*本规格为 Phase 1（AI Code Judge 独立运行）设计。Requirement Ambiguity Hunter 作为子模块在 Phase 2 集成。*
