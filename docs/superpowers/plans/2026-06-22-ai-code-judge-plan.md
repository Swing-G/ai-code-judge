# AI Code Judge Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a Python MCP Server (5 tools) + multi-platform Skill files.

**Architecture:** FastMCP server -> 5 deterministic analysis tools. Claude Code Skill (markdown) -> orchestrates tool calls, formats report.

**Tech Stack:** Python 3.11+, FastMCP, unidiff, httpx, PyYAML. No tree-sitter.

## Global Constraints

- Python >= 3.11, `uvx ai-code-judge-server` zero-config
- No native compilation dependencies
- Supported: Java, Python, JS/TS, Go (regex rules per language)
- Partial failure must not block other tools

---

### Task 1: Project scaffold + data models

**Files:**
- Create: `mcp-server/pyproject.toml`
- Create: `mcp-server/src/ai_code_judge/__init__.py`
- Create: `mcp-server/src/ai_code_judge/models/__init__.py`
- Create: `mcp-server/src/ai_code_judge/models/diff.py`
- Create: `mcp-server/src/ai_code_judge/models/requirement.py`
- Create: `mcp-server/src/ai_code_judge/models/report.py`

**Interfaces:**
- Consumes: nothing
- Produces: `DiffFile`, `DiffHunk`, `DiffLine`, `DiffSummary` (diff.py); `Requirement`, `Ambiguity`, `RequirementsSummary` (requirement.py); `Risk`, `RiskSummary`, `ChangedFile`, `TestCoverageSummary`, `Inconsistency`, `ApiConsistencySummary` (report.py)

**Reference:** Spec Section 4 for all field definitions

- [ ] **Step 1:** Write `pyproject.toml` with deps: mcp>=1.0.0, unidiff>=0.7.0, pyyaml>=6.0, httpx>=0.27.0, hatchling build
- [ ] **Step 2:** Write `diff.py` — 4 dataclasses: DiffLine (type Literal, content), DiffHunk, DiffFile (status Literal, language, changes dict, hunks), DiffSummary
- [ ] **Step 3:** Write `requirement.py` — 3 dataclasses: Ambiguity, Requirement (with acceptance_criteria, dependencies, ambiguities), RequirementsSummary
- [ ] **Step 4:** Write `report.py` — 7 dataclasses: Risk, RiskSummary, ChangedFile, TestCoverageSummary, Inconsistency, ApiConsistencySummary
- [ ] **Step 5:** Write both `__init__.py` with explicit re-exports of all public types
- [ ] **Step 6:** Verify: `uv run python -c "from ai_code_judge.models import DiffFile, Requirement, Risk, ChangedFile, Inconsistency; print('OK')"` -> OK
- [ ] **Step 7:** Commit: `feat: scaffold project with data models for diff, requirements, and report`

---

### Task 2: fetch_diff — local git diff mode (TDD)

**Files:**
- Create: `mcp-server/src/ai_code_judge/tools/__init__.py`
- Create: `mcp-server/src/ai_code_judge/tools/fetch_diff.py`
- Create: `mcp-server/tests/__init__.py`
- Create: `mcp-server/tests/test_fetch_diff.py`
- Create: `mcp-server/tests/fixtures/sample.diff`

**Consumes:** DiffFile/DiffHunk/DiffLine/DiffSummary from Task 1
**Produces:** `fetch_diff(source="local", local_path=str, base_branch=str) -> dict`
**Reference:** Spec Section 4.1

- [ ] **Step 1:** Create `fixtures/sample.diff` — a minimal Java diff: 1 file (AuthService.java), 1 hunk, 3 added lines, 1 removed line
- [ ] **Step 2:** Write 4 failing tests: `test_parses_sample_diff_file_count`, `test_parses_hunk_lines`, `test_detects_java_language`, `test_empty_diff_returns_empty_files`
- [ ] **Step 3:** Run `uv run pytest tests/test_fetch_diff.py -v` -> 4 FAIL (ImportError)
- [ ] **Step 4:** Implement `LANGUAGE_MAP` (extension -> language), `detect_language()`, `parse_unified_diff()` using `unidiff.PatchSet`, `fetch_diff_local()` via `subprocess.run(["git", "diff", f"{base}...HEAD"])`, `fetch_diff()` dispatcher (source="pr" raises NotImplementedError)
- [ ] **Step 5:** Run tests -> 4 PASS
- [ ] **Step 6:** Commit: `feat: fetch_diff local mode — parse git diff into structured format`

---

### Task 3: fetch_diff — GitHub PR mode (TDD)

**Files:**
- Modify: `mcp-server/src/ai_code_judge/tools/fetch_diff.py` (replace fetch_diff_pr placeholder)
- Modify: `mcp-server/tests/test_fetch_diff.py` (add PR tests)

**Produces:** `parse_pr_url(url) -> (owner, repo, number)`, `fetch_diff_pr(url, token) -> dict`

- [ ] **Step 1:** Add `TestParsePrUrl` (3 tests: standard URL, trailing slash, invalid URL raises ValueError) and `TestFetchDiffPr` (2 tests with mock httpx: basic fetch, token in headers)
- [ ] **Step 2:** Run PR tests -> FAIL (NotImplementedError on fetch_diff_pr)
- [ ] **Step 3:** Implement `parse_pr_url()` with regex `github\.com/([^/]+)/([^/]+)/pull/(\d+)`, `fetch_diff_pr()` using `httpx.Client` with GitHub API `Accept: application/vnd.github.v3.diff` header, error handling for 404 and 403
- [ ] **Step 4:** Run all fetch_diff tests -> 9 PASS
- [ ] **Step 5:** Commit: `feat: fetch_diff PR mode — fetch and parse GitHub PR diffs`

---

### Task 4: parse_requirements tool (TDD)

**Files:**
- Create: `mcp-server/src/ai_code_judge/tools/parse_requirements.py`
- Create: `mcp-server/tests/test_parse_requirements.py`
- Create: `mcp-server/tests/fixtures/sample-requirements.md`

**Produces:** `parse_requirements(source, file_path, text, pr_url) -> dict`
**Reference:** Spec Section 4.2 (ambiguity detection rules table)

- [ ] **Step 1:** Create `fixtures/sample-requirements.md` — 5 requirements (3 functional, 1 non-functional, 1 with deliberate ambiguity like "多次" and "保证安全")
- [ ] **Step 2:** Write 6 tests: `TestDetectAmbiguities` (4 tests: vague threshold "多次", untestable "保证安全", vague time "快速", clear text no ambiguity), `TestParseRequirementsFile` (2 tests: parses from file, detects ambiguities in file)
- [ ] **Step 3:** Run tests -> FAIL (ImportError)
- [ ] **Step 4:** Implement `AMBIGUITY_PATTERNS` (5 regex rules: vague time/threshold/quality/role/session), `detect_ambiguities()`, `suggest_missing_edge_cases()` (6 edge case categories), `parse_markdown_requirements()` (regex-based numbered list extraction), `parse_requirements()` dispatcher
- [ ] **Step 5:** Run tests -> 6 PASS
- [ ] **Step 6:** Commit: `feat: parse_requirements tool — parse markdown reqs and detect ambiguities`

---

### Task 5: Risk engine — base class + language-agnostic rules (TDD)

**Files:**
- Create: `mcp-server/src/ai_code_judge/rules/__init__.py`
- Create: `mcp-server/src/ai_code_judge/rules/base.py`
- Create: `mcp-server/src/ai_code_judge/rules/hardcoded_secret.py`
- Create: `mcp-server/src/ai_code_judge/rules/todo_markers.py`
- Create: `mcp-server/tests/test_rules_agnostic.py`

**Produces:** `BaseRule` ABC, `HardcodedSecretRule`, `TodoMarkerRule`
**Reference:** Spec Section 4.3 (language-agnostic rules)

- [ ] **Step 1:** Write `base.py` — ABC with class attrs (`rule_id`, `category`, `severity`, `title`, `explanation`, `fix_suggestion`, `languages`), `applies_to(language)`, `_make_risk(file, line, snippet)`, abstract `match(hunks, file_path, language) -> list[dict]`
- [ ] **Step 2:** Write `hardcoded_secret.py` — 4 regex patterns (password="...", api_key="...", token=sk-/ghp_, private_key BEGIN), ignores env var / process.env / System.getenv patterns, severity=high
- [ ] **Step 3:** Write `todo_markers.py` — matches TODO/FIXME/HACK/XXX/ in added lines only (not context), severity=medium
- [ ] **Step 4:** Write `__init__.py` with `ALL_RULES = [HardcodedSecretRule(), TodoMarkerRule()]`
- [ ] **Step 5:** Write 6 tests: TestHardcodedSecretRule (detects password, ignores env var, detects api_key, ignores short strings), TestTodoMarkerRule (detects TODO, ignores context lines)
- [ ] **Step 6:** Run tests -> 6 PASS
- [ ] **Step 7:** Commit: `feat: risk engine base + language-agnostic rules (secrets, TODOs)`

---

### Task 6: Java risk rules — 7 rules (TDD)

**Files:**
- Create: `mcp-server/src/ai_code_judge/rules/null_safety.py` (3 rules)
- Create: `mcp-server/src/ai_code_judge/rules/sql.py` (1 rule)
- Create: `mcp-server/src/ai_code_judge/rules/auth.py` (1 rule)
- Create: `mcp-server/src/ai_code_judge/rules/concurrency.py` (1 rule)
- Create: `mcp-server/src/ai_code_judge/rules/resource_leak.py` (1 rule)
- Create: `mcp-server/tests/test_rules_java.py`
- Modify: `mcp-server/src/ai_code_judge/rules/__init__.py` (register all 7 Java rules)

**Produces:** NullRedisReturnRule, NullOptionalGetRule, MissingRequestValidationRule, RawSqlConcatRule, PublicSensitiveEndpointRule, SynchronizedOnRequestRule, ConnectionNoFinallyRule
**Reference:** Spec Section 4.3 (Java rules table)

- [ ] **Step 1:** Write `null_safety.py` — NullRedisReturnRule (redis.get() + .equals() without null check, high), NullOptionalGetRule (.get() without isPresent/orElse, medium), MissingRequestValidationRule (Controller method without @Valid, medium)
- [ ] **Step 2:** Write `sql.py` — RawSqlConcatRule (string + concat SQL or MyBatis ${}, high)
- [ ] **Step 3:** Write `auth.py` — PublicSensitiveEndpointRule (/delete|/admin path without @PreAuthorize, medium)
- [ ] **Step 4:** Write `concurrency.py` — SynchronizedOnRequestRule (synchronized in non-test file, medium)
- [ ] **Step 5:** Write `resource_leak.py` — ConnectionNoFinallyRule (new Connection/HttpClient/InputStream without try-with-resources, medium)
- [ ] **Step 6:** Update `__init__.py` — import all 7, append to ALL_RULES
- [ ] **Step 7:** Write 12 tests (2 per rule: positive hit + negative/ignores, except 3 for null_safety)
- [ ] **Step 8:** Run tests -> 12 PASS
- [ ] **Step 9:** Commit: `feat: Java risk rules — null safety, SQL injection, auth bypass, concurrency, resource leak`

---

### Task 7: Python risk rules — 5 rules (TDD)

**Files:**
- Create: `mcp-server/src/ai_code_judge/rules/python_rules.py`
- Create: `mcp-server/tests/test_rules_python.py`
- Modify: `mcp-server/src/ai_code_judge/rules/__init__.py` (register all 5)

**Produces:** BareExceptRule, SqlInjectionFStringRule, RequestWithoutTimeoutRule, MutableDefaultArgRule, OsSystemInjectionRule
**Reference:** Spec Section 4.3 (Python rules table)

- [ ] **Step 1:** Write `python_rules.py` — 5 rules: BareExceptRule (except: without type, medium), SqlInjectionFStringRule (f-string SQL, high), RequestWithoutTimeoutRule (requests.get() without timeout, medium), MutableDefaultArgRule (def f(items=[]), low), OsSystemInjectionRule (os.system with variable concat, high)
- [ ] **Step 2:** Update `__init__.py` — import and register all 5
- [ ] **Step 3:** Write 8 tests (positive + negative for each, except 2 for MutableDefaultArgRule which tests both [] and {})
- [ ] **Step 4:** Run tests -> 8 PASS
- [ ] **Step 5:** Commit: `feat: Python risk rules — bare except, SQL fstring, missing timeout, mutable default, command injection`

---

### Task 8: scan_risk_patterns tool (TDD)

**Files:**
- Create: `mcp-server/src/ai_code_judge/tools/scan_risks.py`
- Create: `mcp-server/tests/test_scan_risks.py`
- Modify: `mcp-server/src/ai_code_judge/tools/__init__.py`

**Consumes:** ALL_RULES from Task 7
**Produces:** `scan_risk_patterns(diff_json, language, rules) -> dict`

- [ ] **Step 1:** Write 4 tests: scan Java diff finds null_safety risk, scan Python diff finds error_handling risk, filter by rule category, empty diff returns empty risks
- [ ] **Step 2:** Run -> FAIL (ImportError)
- [ ] **Step 3:** Implement: iterate diff.files -> for each file, iterate ALL_RULES -> filter by language (`rule.applies_to(file_lang)`) and rule set -> `rule.match(hunks, file_path, file_lang)` wrapped in try/except -> aggregate with severity counts and categories_found
- [ ] **Step 4:** Run -> 4 PASS
- [ ] **Step 5:** Commit: `feat: scan_risk_patterns tool — run all rules against structured diff`

---

### Task 9: check_test_coverage tool (TDD)

**Files:**
- Create: `mcp-server/src/ai_code_judge/tools/check_tests.py`
- Create: `mcp-server/tests/test_check_tests.py`
- Create: `mcp-server/tests/fixtures/mock_repo/src/main/java/com/example/AuthService.java`
- Create: `mcp-server/tests/fixtures/mock_repo/src/test/java/com/example/AuthServiceTest.java`
- Modify: `mcp-server/src/ai_code_judge/tools/__init__.py`

**Produces:** `check_test_coverage(diff_json, repo_path) -> dict`
**Reference:** Spec Section 4.4

- [ ] **Step 1:** Create mock repo: `AuthService.java` (methods: verifyCode, resendCode), `AuthServiceTest.java` (only testVerifyCode)
- [ ] **Step 2:** Write 7 tests: `TestFindTestFile` (2: finds by convention, returns None for missing), `TestExtractAddedMethods` (2: Java methods, Python methods), `TestCheckTestCoverage` (3: finds untested method, reports missing cases, handles empty diff)
- [ ] **Step 3:** Run -> FAIL
- [ ] **Step 4:** Implement: `METHOD_PATTERNS` dict (regex per language), `TEST_FILE_CONVENTIONS` dict (naming generators per language), `detect_lang_from_path()`, `extract_added_methods()`, `find_test_file()` (search src/test/, tests/, test/ roots with naming conventions), `find_tested_methods()` (scan test file for method names), `suggest_missing_test_cases()` (keyword-based suggestion map), `check_test_coverage()` orchestrator
- [ ] **Step 5:** Run -> 7 PASS
- [ ] **Step 6:** Commit: `feat: check_test_coverage tool — find untested methods and suggest missing test cases`

---

### Task 10: compare_api_consistency tool (TDD)

**Files:**
- Create: `mcp-server/src/ai_code_judge/tools/compare_apis.py`
- Create: `mcp-server/tests/test_compare_apis.py`
- Create: `mcp-server/tests/fixtures/sample-api.yaml` (OpenAPI 3.0, one endpoint, 3 response codes)
- Modify: `mcp-server/src/ai_code_judge/tools/__init__.py`

**Produces:** `compare_api_consistency(diff_json, api_doc_source, api_doc_path, api_doc_url) -> dict`
**Reference:** Spec Section 4.5

- [ ] **Step 1:** Create `sample-api.yaml` — POST /api/auth/phone-login with response fields (token, userId, nickname) and error codes (400, 429, 500)
- [ ] **Step 2:** Write 3 tests: `TestExtractEndpointsFromDiff` (extracts POST /api/auth/phone-login from Java controller diff), `TestParseOpenapiEndpoints` (parses yaml into flat endpoint map), `TestCompareApiConsistency` (detects that code returns "avatar" but doc has "nickname")
- [ ] **Step 3:** Run -> FAIL
- [ ] **Step 4:** Implement: `JAVA_MAPPING`/`PYTHON_ROUTE`/`EXPRESS_ROUTE` regexes, `extract_endpoints_from_diff()`, `extract_return_fields()` (Map.of / dict literal patterns), `parse_openapi_endpoints()` (yaml.safe_load -> flat {path: {method: {responses}}}), `compare_api_consistency()` — compare endpoint existence, response fields (code_only vs doc_only), error codes
- [ ] **Step 5:** Run -> 3 PASS
- [ ] **Step 6:** Commit: `feat: compare_api_consistency tool — detect endpoint and response field mismatches`

---

### Task 11: MCP server entry point — register all 5 tools

**Files:**
- Create: `mcp-server/src/ai_code_judge/server.py`
- Create: `mcp-server/tests/test_server.py`

**Consumes:** All 5 tool functions from Tasks 2-10
**Produces:** `main()` entry point, 5 FastMCP-registered tools

- [ ] **Step 1:** Write `server.py` — `mcp = FastMCP("ai-code-judge")`, 5 `@mcp.tool()` decorated functions: `tool_fetch_diff`, `tool_parse_requirements`, `tool_scan_risk_patterns`, `tool_check_test_coverage`, `tool_compare_api_consistency`. Each wraps the corresponding tool function with docstrings from the spec
- [ ] **Step 2:** Write `test_server.py` — `test_server_has_five_tools` (verify all 5 tool names in mcp._tool_manager), `test_fetch_diff_tool_accepts_local_params` (smoke test: call with local_path=".", verify "files" and "summary" in result)
- [ ] **Step 3:** Run server tests -> 2 PASS
- [ ] **Step 4:** Verify: `uv run python -c "from ai_code_judge.server import mcp; print(f'MCP server ready: {mcp.name}')"` -> `MCP server ready: ai-code-judge`
- [ ] **Step 5:** Run full test suite: `uv run pytest tests/ -v --tb=short` -> all ~50 tests green
- [ ] **Step 6:** Commit: `feat: MCP server entry point — register all 5 tools with FastMCP`

---

### Task 12: Claude Code Skill markdown

**Files:**
- Create: `skills/claude-code/ai-code-judge.md`

**Produces:** `/ai-code-judge` slash command
**Reference:** Spec Section 6 (report template) and Section 7 (user interaction flow)

**Content structure to implement:**
1. Role definition: "You are an AI code acceptance reviewer..."
2. Phase 1 (Collect Inputs): Ask user for diff source (PR/local) and requirements (file/text), one question at a time
3. Phase 2 (Execute Analysis): Ordered MCP tool calls — `tool_fetch_diff` -> `tool_parse_requirements` -> `tool_scan_risk_patterns` -> `tool_check_test_coverage` -> `tool_compare_api_consistency` (optional)
4. Phase 3 (Generate Report): Fixed 6-section template — merge recommendation logic (high risks or low coverage = don't merge), requirement coverage table (semantic matching: requirement keywords vs diff lines vs risks), risk table (from scan_risk_patterns output), API consistency table (from compare_api_consistency), test gaps table (from check_test_coverage), improvement priority ranking (by severity x impact)
5. Error handling: partial failure OK, skip sections gracefully, mark skipped sections
6. Language: Report body in Chinese, code terms in English

- [ ] **Step 1:** Write the complete markdown (expect ~150-200 lines following the structure above)
- [ ] **Step 2:** Verify well-formed: `wc -l skills/claude-code/ai-code-judge.md`
- [ ] **Step 3:** Commit: `feat: Claude Code Skill — /ai-code-judge slash command with report template`

---

### Task 13: Codex & Cursor Skill files

**Files:**
- Create: `skills/codex/ai-code-judge.md`
- Create: `skills/cursor/cursor-rule.txt`

- [ ] **Step 1:** Write `skills/codex/ai-code-judge.md` — same content as Claude Code skill, adapt MCP tool naming to Codex convention (`mcp__ai-code-judge__tool_*`)
- [ ] **Step 2:** Write `skills/cursor/cursor-rule.txt` — concise rule referencing the MCP tools: when reviewing AI-generated code, use these MCP tools in order, follow the standard report template
- [ ] **Step 3:** Commit: `feat: Codex and Cursor skill files for multi-platform support`

---

### Task 14: README + final integration verification

**Files:**
- Create: `README.md`
- Create: `mcp-server/README.md`

- [ ] **Step 1:** Write root `README.md` — project intro ("AI Code Judge — AI code acceptance reviewer"), install (`uvx ai-code-judge-server`), Claude Code config json snippet, supported platforms table, capabilities list (5 analysis dimensions), project structure tree, License (MIT)
- [ ] **Step 2:** Write `mcp-server/README.md` — dev setup (`uv sync`), tool table with descriptions, test command, architecture note
- [ ] **Step 3:** Run full test suite one final time: `cd mcp-server && uv run pytest tests/ -v --tb=short` -> all ~50 tests pass
- [ ] **Step 4:** Commit: `docs: README and final integration verification`

---

## Summary

| Task | Component | Tests | Dependencies |
|:----:|-----------|:-----:|:------------:|
| 1 | Scaffold + data models | import check | none |
| 2 | fetch_diff local mode | 4 | Task 1 |
| 3 | fetch_diff PR mode | 5 | Task 2 |
| 4 | parse_requirements | 6 | Task 1 |
| 5 | Risk engine base + agnostic | 6 | Task 1 |
| 6 | Java risk rules (7) | 12 | Task 5 |
| 7 | Python risk rules (5) | 8 | Task 5 |
| 8 | scan_risk_patterns | 4 | Tasks 6-7 |
| 9 | check_test_coverage | 7 | Task 1 |
| 10 | compare_api_consistency | 3 | Task 1 |
| 11 | MCP server assembly | 2 | Tasks 2-10 |
| 12 | Claude Code Skill | manual | Task 11 |
| 13 | Codex + Cursor Skills | manual | Task 12 |
| 14 | README + final verify | full suite | all |

**Total:** 14 tasks, ~57 tests, 3 Skill files, 2 READMEs

**Parallelization:** Tasks 4, 5, 9, 10 can run in parallel after Task 1. Tasks 6, 7 can run in parallel after Task 5. Tasks 12, 13 can run in parallel after Task 11.
