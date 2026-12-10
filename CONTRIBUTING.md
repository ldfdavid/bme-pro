# 协作者使用指南（怎么用这个仓库）

> 给从未用过 Git/GitHub 的组员。照着「一、二」做一次（约 10 分钟），之后每次改代码只做「三、日常流程」。
> 组长额外要做的事在「五」。让 AI 帮忙的人在「八」。

## 〇、一句话流程

**改代码 = 在自己分支改自己的层 → 跑测试 → 开 PR → 组长合并。** 永远不直接往 `main` 推。

## 一、一次性准备（每人做一次）

### 1. GitHub 账号
- 没有就注册：<https://github.com/signup>
- 把**用户名**发给组长，让组长把你加为 collaborator（私有仓库，不加进不来）。

### 2. 装 Git
- macOS：终端里 `xcode-select --install`（或 `brew install git`）
- Windows：到 <https://git-scm.com/download/win> 下载安装，一路默认；装完用「Git Bash」做下面所有操作
- 验证：`git --version`

### 3. 装 uv
- macOS：`brew install uv`（或 `curl -LsSf https://astral.sh/uv/install.sh | sh`）
- Windows（PowerShell）：`powershell -c "irm https://astral.sh/uv/install.ps1 | iex"`
- 验证：`uv --version`

### 4. 配身份（这步决定「是谁改的」，必须做对）

本地 `git blame` / `git log` 看到的作者，就是这里设的 `user.name` + `user.email`。
**四个人必须各设各的、互不相同**，否则谁都分不清哪个提交是谁做的。

```bash
git config --global user.name "你的真名"      # 用真名，别用 A/B/C 代号
git config --global user.email "你的 noreply 邮箱"
```

邮箱怎么填（二选一，推荐第一种）：
- **推荐**：GitHub → 右上角头像 → Settings → Emails，页面上有一段
  `<数字>+<用户名>@users.noreply.github.com`，复制它。GitHub 能把你的本地提交
  链接到你的账号，又不暴露真实邮箱。
- 或直接填注册 GitHub 用的邮箱（会出现在提交历史里，介意就选上面这种）。

设完验证，确认每个人的值互不相同：
```bash
git config --global user.name
git config --global user.email
```

### 5. 配访问权限（二选一）

**推荐：SSH key（配一次，以后不用输密码）**
```bash
ssh-keygen -t ed25519 -C "你的邮箱"   # 一路回车
cat ~/.ssh/id_ed25519.pub            # 复制这行（ssh-ed25519 开头）
```
把复制的内容贴到 GitHub → 右上角头像 → Settings → SSH and GPG keys → New SSH key。

**或：HTTPS + Personal Access Token（PAT）**
GitHub → Settings → Developer settings → Personal access tokens → Tokens (classic) →
Generate new token，勾 `repo`，生成后复制保存；之后 clone 时把 token 当密码输入。

## 二、首次拉取 + 建环境

```bash
git clone git@github.com:ldfdavid/bme-pro.git   # 用 SSH
# 或 HTTPS：git clone https://github.com/ldfdavid/bme-pro.git
cd bme-pro
uv sync
uv run python -m unittest discover -s tests -t tests   # 看到 158 tests OK 就对了
# （测试数 2026-12-10 由旧值 71 更正；最终值由组长收尾统一）
```

> 注意：把仓库 clone 到自己电脑的普通目录里，**不要放进网盘/Dropbox/OneDrive/坚果云同步目录**，会损坏 `.git`。

### 放数据（重要）
数据**不在 git 里**。从组长那里拿到数据后，把 73 个以 id 命名的文件夹放到：
```
data/Sleepmat_Watch_Data/<participant_id>/
```
git 会自动忽略它们，**不要** `git add` 数据。

## 三、日常改代码（每次照做）

只改**你自己那层**的文件（见「四」）。流程：

```bash
# 1) 先同步最新
git switch main
git pull --rebase

# 2) 开自己的分支（名字带你的代号）
git switch -c <你的代号>-<改什么>
# 例：b-时区排序  c-界面配色  d-文献补充

# 3) 改代码……只改自己层的文件

# 4) 跑测试，必须全绿
uv run python -m unittest discover -s tests -t tests

# 5) 明确列出文件后逐个 git add（绝不 git add . ！）
git add src/adlight/sensing/readers.py   # 换成你自己的文件
git commit -m "sensing: 修正时区排序"     # 格式：<层>: <做了什么>

# 6) 推分支
git push -u origin <你的代号>-<改什么>
```

然后打开 GitHub 网页 → 本仓库 → 会看到「Compare & pull request」按钮 → 点它 →
**PR 标题用 `<你的代号>: <做了什么>` 开头**（例：`B: 修正时区排序`）→
按模板**只勾一个层** → 填「改了什么」→ 提交，等组长审批。

### 本地怎么查「这文件是谁改的 / 这个提交是谁的」

不用开网页，本地几条命令就能分清：

```bash
# 某文件每一行是谁写的、是哪个提交改的
git blame src/adlight/sensing/readers.py

# 只看某个人提交过什么
git log --oneline --author="B的真名"

# 统计每个人各自提交了几次（最直观的分工清单）
git shortlog -sn -e --all
```

> `git blame` / `git log --author` / `git shortlog` 依据的就是「一.4」里设的
> `user.name` + `user.email`。所以那步没做对，这里就分不清人。

## 四、每人负责改哪些文件（别碰别人的）

**看文件所在目录，就知道是谁负责的**——完整清单见 [`docs/00-report/team.md`](docs/00-report/team.md)
的「owner 速查」表，那是唯一真相源，这里只列一份精简版：

| 成员 | 你负责的文件/目录（精简） |
|---|---|
| A | `src/adlight/config.py`、`decision/`、`execution/`、`cli.py`、`docs/40-safety/`、`docs/90-adr/` |
| B | `src/adlight/sensing/`、`validation/`、`simulate.py`、`scripts/`、`data/`、`docs/30-validation/`、兼容层 `io.py`/`metrics.py`/`quality.py`/`phase/` |
| C | `ui/`、`src/adlight/feedback/`、`docs/50-ui/` |
| D | `docs/10-literature/`、`docs/00-report/`、`figures/` |

> 判断「这文件是谁的」：先看它在哪个目录，再对上面这张表。**`config.py` 只有 A 能改**，其他人要改参数先找 A。
> 不在表里的目录（如 `tests/`、`outputs/`）按 `team.md` 里的规则归。

## 五、组长额外要做的事

1. Settings → Collaborators：加 3 个成员的账号。
2. Settings → Branches → 给 `main` 加保护：Require a pull request before merging、
   Require review from Code Owners、Restrict who can push to matching branches（仅组长）。
3. 确认 `.github/CODEOWNERS` 里的用户名是你自己。
4. 有人开 PR 后，在网页上审 → 通过就点 **Merge**（建议 Squash and merge）。

## 六、收到意见要改 PR / 合并冲突（进阶）

**改 PR**：还在自己分支上改 → `git add` → `git commit` → `git push`（同一个分支，PR 自动更新，不用重开）。

**合并冲突**（改了和别人撞上的文件才遇到）：
```bash
git switch main && git pull --rebase
git switch <你的分支> && git rebase main
# 打开报冲突的文件，保留正确的部分
git add <逐个列出解决完冲突的文件>    # 绝不 git add .，防止把数据/缓存带进提交
git rebase --continue
git push --force-with-lease    # 只对自己的分支可以；永远不要对 main
```

## 七、常见报错速查

| 报错 / 现象 | 原因 | 解法 |
|---|---|---|
| `fatal: could not read Username` | 没配 SSH / PAT | 见「一.5」 |
| clone 时 404 | 私有仓库没加你 | 找组长加 collaborator |
| `protected branch` | 在直接 push main | 走分支 + PR |
| `ModuleNotFoundError: adlight` | 没建环境 / 用错解释器 | `uv sync`；命令用 `uv run` 开头 |
| Windows 控制台中文乱码 | 编码 | PowerShell 里 `$env:PYTHONIOENCODING="utf-8"` |
| 手滑 `git add .` 把数据加进去 | 误加数据 | 立即 `git reset`，不要 push，找组长 |

## 八、给让 AI 帮忙的人

让 AI 改代码时，先让它读仓库里的 `AGENTS.md`，并盯住四点：只改你的层、提交前跑
`uv run python -m unittest discover -s tests -t tests`、不要 `git add .` 和不要碰 `config.py`、
**不做破坏性提交**（不 force-push、不删历史、不 `reset --hard`、冲突不覆盖对方）。

## 九、沟通与交接：问题该发在哪

一条原则：

> **有卡点 → 开 Issue。口头交代过的事，也要落到 Issue 或 `team.md`，否则等于没发生。**

| 你要说的 | 放哪 | 为什么 |
|---|---|---|
| 我这块卡住了，需要人帮 | **Issue**，标签 `help wanted` | 能指派到人、能被引用、关掉后留痕 |
| 我下周不在，我的部分交给 X | 改 `docs/00-report/team.md` 的分工表 **+** 开 Issue 指派给 X | 分工表是唯一真相源，Issue 负责跟踪 |
| 这个设计要改 | `docs/90-adr/` 新建一篇 ADR | 决定要留下理由和代价 |
| 这次改动为什么这么写 | PR 描述 | 与改动绑定，评审时一起看 |
| 一个还没定的事，需要讨论 | **Issue**，标签 `question` | 讨论完关掉，或转成 ADR |

**别把交接写在 PR 描述里。** PR 合并后就沉底了，三个月后没人翻得到。
**也别只在群聊里说。** 消息刷过去就没了，没法指派、没法引用、没法关闭。

### 一条协助请求怎么写

标题：`[协助] <层>: <一句话说清卡点>`

例：`[协助] sensing: 温度锚点缺真实数据，无法标定 Δ1`

正文四段，缺一段别人就没法接：

```markdown
## 我在做什么

## 卡在哪

## 需要谁帮什么
<!-- @具体的人 + 具体动作，不要写"有人帮忙看看" -->

## 截止时间
```

仓库里配了模板：新建 Issue 时选 **「协助请求」**，四段会自动填好。
文件在 [`.github/ISSUE_TEMPLATE/help.md`](.github/ISSUE_TEMPLATE/help.md)。

### 标签约定

在 Settings → Labels 里建这三个（颜色随意）：

| 标签 | 含义 |
|---|---|
| `help wanted` | 需要别人接手或协助 |
| `question` | 还没定，需要讨论 |
| `blocked` | 卡在外部依赖（设备、数据、审批），不是自己能解决的 |

### 关掉 Issue 的规矩

- 解决了 → 写一句结论再 **Close**
- 转成设计决定 → 在 Issue 里写「转为 ADR-0007」再 Close
- 决定不做 → 写清原因再 Close

**不要直接删 Issue**：删了就查不到「为什么当时没做」。
