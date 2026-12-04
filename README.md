<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/banner-dark.png" />
    <source media="(prefers-color-scheme: light)" srcset="assets/banner-light.png" />
    <img alt="Antigravity × Codex — Codex Orchestration" src="assets/banner-light.png" width="720" />
  </picture>
</p>

<p align="center">
  <strong>让 Google Antigravity 稳稳指挥本地 <code>codex exec</code> 写代码、修 Bug，少踩坑、省额度。</strong><br/>
  不用不占上下文 · 跑完零 Token 核查 · 返工接着改、卡壳自动接管 · 多路并行不撞车
</p>

<p align="center">
  简体中文 | <a href="./README_EN.md">English</a>
</p>

---

## 为什么需要它？

让 Google Antigravity 指挥本地 `codex` CLI（比如用 GPT-6.2 跑 `codex exec`）写代码、修 Bug 或多路并行时，报错其实不可怕，真正折腾人的是那些“表面跑通、背后埋雷”的情况。如果只看 `exit 0` 和它的总结，下面这些坑几乎都会踩一遍：

- **报喜不报忧、假成功**：测试挂了、工具缺了或功能没做完，报告里照样写“已完成”；撞上风控 0 产出、后台跑着跑着停下来反问问题、跑完测试卡死不动或输出空文件，退出码依然可能是 `0`。
- **偷懒缩水、顺手改坏别处**：干到一半留 `TODO` / `NotImplementedError` 交差，或者没打招呼就禁用按钮、删掉已有工具（`tools.pop(...)`），把没做的东西藏进“已知限制”，甚至顺手改坏对外接口和部署入口。
- **乱动不该改的文件、弄脏环境**：改到任务范围之外的代码（修好 A 顺手改崩 B）、为了迁就废弃代码把正常类型改乱、在仓库留下缓存目录，甚至翻动宿主机缓存把本机环境搞坏。
- **多路并行暗中打架**：多个 Codex 同时改代码时互相踩文件；就算 Git 合并没报冲突，逻辑也可能已经撞车（比如各自建了不兼容的同名工具、测试环境变量互相覆盖、后合入的逻辑覆盖了前面写好的字段），或者并行开太满把 CPU 拖到测试超时。
- **命令行和沙箱各种报错**：直接把长提示词拼在命令里被反引号搞崩、新版 CLI 不认 `--full-auto` 这类旧参数、`-s workspace-write` 拦住本地端口监听和 Docker，或者把画图任务错派给本来不能生图的 `codex exec`。
- **额度烧得快、验收走过场**：小改动也开最高思考档位、打回返工每次重读整个仓库、撞风控一直死循环重试、每改完一步就跑全量测试，还把规则塞进全局提示词让平时聊天也白花 Token；验收时测试偶发失败“重跑绿了就过”，界面、配置切换和真实数据量都没真正测。

本项目把多仓库实战里攒下的防坑做法，整理成了一套**通用、开箱即用的 Antigravity Plugin + 独立 Skill**。

---

## 目录结构

```text
antigravity-codex-orchestration/
├── plugin.json                                     # Antigravity 插件清单
├── assets/
│   ├── banner-light.png                            # 浅色主题横幅 Logo
│   ├── banner-dark.png                             # 深色主题横幅 Logo
│   └── logo.png                                    # Antigravity 插件方形图标
├── skills/codex-orchestration/
│   ├── SKILL.md                                    # 核心派活、审查与验收规范
│   ├── resources/output_schema.json                # `codex exec --output-schema` 严格 JSON Schema
│   ├── scripts/audit_codex_run.py                  # 零 Token 自动核查脚本（结构/边界/diff/日志）
│   └── references/parallel_worktrees.md            # 多路并行 worktree 隔离与合并指南（按需加载）
├── tests/test_audit_codex_run.py                   # 标准库单元测试
└── .github/workflows/ci.yml                        # GitHub Actions 校验流水线
```

### 核心能力

1. **平时不占上下文，用时自动生效**：不往全局常驻规则里塞东西，日常不调 Codex 的对话零额外 Token；只有当你让它调本地 Codex 时才会自动加载。
2. **派活先划清边界，按难度省着用额度**：每次把任务写进临时文件传给 Codex（`- < prompt.md`），提前说清“改哪几个文件、哪儿别碰、路径和坑点在哪、跑什么命令自检”，再按改动大小挑思考档位——小修不开高配，少乱改、少烧周额度。
3. **不信口头汇报，跑完脚本秒查真假**：用 `--output-schema` 要求它把状态、改动文件、没做完或跳过的项老实填进 JSON；跑完先跑自带的 Python 脚本，零 Token 毫秒级查出越界修改、静默崩溃、假 `exit 0` 和暗中缩水。
4. **返工接着改，卡壳自动接管**：Review 打回时直接用 `codex exec resume` 接着上次会话改，不用重读一遍整个仓库；如果同一个问题改两次还不对，或者撞上安全风控，立刻停手换 Antigravity 自己来，不原地死循环。
5. **多路并行不撞车，合入统一验收**：同时开多个 Codex 干活时，用 `git worktree` 互相隔离，合入前专门查一遍“没报冲突但逻辑打架”的暗坑；每路完事只做快审，整波合入后统一跑 **1 次** lint 和全量测试，看网页截图、换配置测试、大数据量抽查只在改到相关功能时才跑。

---

## 安装方式

### 方式一：作为 Antigravity Plugin 安装（推荐）

直接克隆到全局插件目录即可自动生效，并可在 Customizations / Plugins 面板一键开关：

```bash
mkdir -p ~/.gemini/config/plugins
git clone https://github.com/lintsinghua/antigravity-codex-orchestration.git \
  ~/.gemini/config/plugins/codex-orchestration
```

或仅对单个项目生效：

```bash
mkdir -p <你的项目>/.agents/plugins
git clone https://github.com/lintsinghua/antigravity-codex-orchestration.git \
  <你的项目>/.agents/plugins/codex-orchestration
```

可使用 Antigravity CLI 做严格清单校验：

```bash
agy plugin validate --strict ~/.gemini/config/plugins/codex-orchestration
```

后续更新插件只需拉取最新代码：

```bash
git -C ~/.gemini/config/plugins/codex-orchestration pull
```

### 方式二：仅安装为独立 Skill

```bash
git clone https://github.com/lintsinghua/antigravity-codex-orchestration.git /tmp/codex-orch
mkdir -p ~/.gemini/config/skills
cp -R /tmp/codex-orch/skills/codex-orchestration ~/.gemini/config/skills/codex-orchestration
rm -rf /tmp/codex-orch
```

（项目级安装则复制到 `<你的项目>/.agents/skills/codex-orchestration`。）

---

## 使用方法

### 前置准备

- 已安装并登录本地 `codex` CLI（终端执行 `codex --version` 正常即可）
- 已安装 Python 3.10+（仅用标准库，无需 `pip install` 任何第三方依赖）
- 装好插件后，可在 Antigravity 的 **Customizations / Plugins** 面板确认 **Codex Orchestration Guardrails** 已开启

### 在 Antigravity 里直接用（推荐）

装好后无需额外配置，支持三种触发方式：

1. **斜杠命令显式触发（最稳）**：在聊天框直接输入 `/codex-orchestration`，后面紧跟你的任务即可强制走这套流程：
   ```text
   /codex-orchestration 按刚才确认的方案，用本地 codex cli 实现本次改动并做好回归测试
   ```
2. **自然语言自动触发**：平时懒得打斜杠也行，只要对话里提到让本地 `codex` / `codex cli` / `codex exec` 写代码、修 Bug 或审查代码，Antigravity 会自动加载。
3. **插件快捷提示词**：按 Plugin 方式安装后，在插件页面自带 3 条常用快捷提示词，点一下即可发起。

常见用法示例：

- **交给 Codex 实现功能 / 重构**：
  > `/codex-orchestration 按刚才确认的方案，用本地 codex cli 实现本次改动，改完做好 diff 审查和回归测试。`
- **多路并行修多个独立 Bug**：
  > `/codex-orchestration 这 3 个互不干扰的 Bug 交给本地 codex 开并行 worktree 一起修，合入后统一跑一次全量测试。`
- **做只读代码审查**：
  > `用本地 codex cli 只读审查一下当前仓库的高风险问题，给我一份结构化结论。`
- **指定模型或思考档位**（不指定则默认沿用你本机 Codex CLI 的默认配置）：
  > `/codex-orchestration 用本地 codex（指定 -m <模型名>、高推理档位）重构 src/auth/。`

触发后，Antigravity 会自动按这套流程替你把关：
1. 把允许改动的文件、禁碰区域、已知路径和自检命令写进临时 `.md` 文件，按改动大小挑好思考档位，再调 `codex exec` 执行；
2. 用 `--output-schema` 强制 Codex 交出结构化 JSON 报告，跑完先执行自带的 Python 核查脚本（不耗 Token），再逐项检查 `git diff`；
3. 如果发现假成功、越界改动、测试没过或暗中缩水，用 `codex exec resume` 接着上次会话改；连修 2 次还不行或撞上风控，立刻停手换 Antigravity 自己接管；
4. 全部合入后统一跑 **1 次** lint 和全量测试，再把验证后的真实结果交给你。

### 单独使用零 Token 核查脚本（可选）

即使不用 Antigravity，也可以把里面的核查脚本直接拿去检查任意一次 `codex exec` 的产出：

```bash
python3 skills/codex-orchestration/scripts/audit_codex_run.py \
  --repo /path/to/repo \
  --out /path/to/codex_out.json \
  --log /path/to/codex.log \
  --allow src/module_a \
  --allow tests/test_module_a.py
```

- 退出码 `0`（`CLEAN`）：JSON 状态为 `completed`、无未完成项、改动全部在 `--allow` 范围内、日志和 diff 无异常。
- 退出码 `2`（`NEEDS_REVIEW`）：输出结构化 JSON 问题清单，直接定位越界文件、空输出、崩溃日志或疑似降级改动。

---

## 运行自测

仅依赖 Python 3.10+ 标准库，无第三方依赖：

```bash
python3 -m unittest discover -s tests -v
```

---

## 开源协议

[MIT](./LICENSE)
