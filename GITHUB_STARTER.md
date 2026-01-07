# GitHub 零基础入门（面向完全新手）

本教程从 **零开始** 讲清楚 Git 与 GitHub 的概念、最常见操作、以及你如何把本地项目上传到 GitHub。所有步骤都尽量简化，适合第一次接触的同学。

---

## 1. 先搞清楚 4 个概念

**1) Git**
- 一个“版本管理工具”，记录你每次代码修改。
- 你可以随时回退、比较修改、协作。

**2) GitHub**
- 一个“代码托管网站”。
- 你把代码上传到 GitHub，别人就能看到、协作、提 PR。

**3) 仓库（Repository）**
- 就是一个项目目录（代码 + 文档 + 历史）。

**4) 提交（Commit）**
- 就是“保存一次改动快照”。

---

## 2. 你需要准备什么

1. 一个 GitHub 账号（去官网注册）
2. 本地已经有的项目（你现在的狼人杀项目就是一个）
3. 本地安装了 Git（你服务器上一般都有）

检查 Git 是否已安装：
```bash
git --version
```

---

## 3. 最简单的流程：把本地项目上传到 GitHub

### 步骤 A：在 GitHub 上创建空仓库
1. 打开 GitHub 网站
2. 点击右上角 `+` → New repository
3. 填写仓库名（比如 `werewolf_game`）
4. 选择 **Public** 或 **Private**
5. 不勾选 README / .gitignore / license（因为本地已有）
6. 点击 Create repository

创建完成后，GitHub 会给你一段“远程地址”，例如：
```
https://github.com/你的用户名/你的仓库名.git
```

### 步骤 B：本地初始化 Git
进入你的项目目录：
```bash
cd /staff/jiaqiwei/playground/AI/werewolf_game
```

初始化 Git：
```bash
git init
```

### 步骤 C：把文件加入 Git
```bash
git add .
```

### 步骤 D：创建第一次提交
```bash
git commit -m "init"
```

### 步骤 E：连接远程仓库
把 GitHub 的地址绑定进来：
```bash
git remote add origin https://github.com/你的用户名/你的仓库名.git
```

### 步骤 F：推送到 GitHub
```bash
git branch -M main

git push -u origin main
```

现在打开 GitHub 仓库页面，就能看到你的代码了。

---

## 4. 最常用的 Git 命令（必会）

- 查看当前状态：
```bash
git status
```

- 查看历史提交：
```bash
git log --oneline
```

- 添加修改：
```bash
git add 文件名
```

- 提交：
```bash
git commit -m "说明"
```

- 推送：
```bash
git push
```

- 拉取最新代码：
```bash
git pull
```

---

## 5. 分支 & PR（协作流程）

### 什么是分支？
- 分支就是“从主线复制一个副本”做修改。
- 改完再合并回主分支。

### 分支管理（详细版）
**常见分支类型**
- `main`/`master`：主分支，稳定可用版本
- `feature/xxx`：功能分支（开发新功能）
- `fix/xxx`：修复分支（修 bug）
- `hotfix/xxx`：紧急修复（线上故障）

**分支命名建议**
- 使用小写 + 斜杠风格：`feature/login`, `fix/crash-on-start`
- 一个分支只做一件事，便于审查与回滚

**推荐的分支工作流（个人/小团队通用）**
1. 从主分支拉出新分支  
   ```bash
   git checkout main
   git pull
   git checkout -b feature/xxx
   ```
2. 在新分支上开发、提交  
   ```bash
   git add .
   git commit -m "实现xxx功能"
   ```
3. 推送分支到远程  
   ```bash
   git push -u origin feature/xxx
   ```
4. 在 GitHub 上创建 PR（合并请求）
5. 合并完成后，删除本地与远程分支  
   ```bash
   git checkout main
   git pull
   git branch -d feature/xxx
   git push origin --delete feature/xxx
   ```

**常用分支操作命令**
- 查看分支：`git branch`  
- 切换分支：`git checkout 分支名`  
- 新建并切换：`git checkout -b 新分支名`  
- 删除本地分支：`git branch -d 分支名`  
- 删除远程分支：`git push origin --delete 分支名`  

**合并方式（GitHub 上常见三种）**
- Merge commit：保留完整历史（最清晰）
- Squash merge：把多个提交压成一个提交（历史更干净）
- Rebase merge：线性历史（高级用法，新手可不必用）

### 常见流程
```bash
# 新建分支
git checkout -b my-feature

# 修改后提交
git add .
git commit -m "finish feature"

# 推送到远程
git push -u origin my-feature
```

然后去 GitHub 页面，点击 **Compare & Pull Request**，填写说明，创建 PR。

### PR 是什么意思？（重点解释）
**PR = Pull Request（合并请求）**  
可以理解为“我改好了，申请把我的改动合并到主分支”。  

**PR 的作用**
- 让别人帮你检查代码（Code Review）
- 保证主分支稳定
- 记录这次修改的讨论与历史

**一个 PR 里通常包含：**
- 这次改了什么
- 为什么改
- 影响范围（可能的风险）

**最简单理解：**  
你在分支里做了修改 → 推送到 GitHub → 发起 PR → 审核通过 → 合并到主分支。

---

## 5.1 真实案例流程图（从改动到合并）

下面用“给 README 加一段说明”为例，演示完整流程。

```
本地工作区
  │
  │ 1) 切到主分支并更新
  ▼
git checkout main
git pull
  │
  │ 2) 新建分支
  ▼
git checkout -b feature/readme-tips
  │
  │ 3) 修改文件 + 提交
  ▼
vim README.md
git add README.md
git commit -m "add readme tips"
  │
  │ 4) 推送到 GitHub
  ▼
git push -u origin feature/readme-tips
  │
  │ 5) GitHub 页面创建 PR
  ▼
Compare & Pull Request
  │
  │ 6) 审核 + 合并
  ▼
Merge Pull Request
  │
  │ 7) 清理分支
  ▼
git checkout main
git pull
git branch -d feature/readme-tips
git push origin --delete feature/readme-tips
```

**图解关键点：**
- **分支=隔离区**：你的修改不会直接影响主分支。
- **PR=申请合并**：把你在分支的改动“申请”合入主分支。
- **合并后删除分支**：保持仓库干净。

---

## 5.2 PR 页面你会看到什么（一步步）

当你在 GitHub 上点击 **Compare & Pull Request** 后，会看到：  
1. **Title（标题）**：写清楚改了什么，例如 “Add README tips”  
2. **Description（描述）**：简单说明改动原因、影响范围  
3. **Files changed**：GitHub 会显示你改了哪些行  
4. **Merge 按钮**：如果没有冲突，就可以合并  

**最小模板（直接复制即可）：**
```
## 改了什么
- 在 README 增加使用说明

## 为什么改
- 方便新手快速上手

## 影响范围
- 仅文档，无代码逻辑影响
```

---

## 5.3 常见“真实场景”举例

### 场景 A：你修了一个 bug
```
分支名: fix/startup-crash
commit: "fix crash on startup"
PR 标题: "Fix crash on startup"
```

### 场景 B：你新增了一个功能
```
分支名: feature/new-role
commit: "add new role: wizard"
PR 标题: "Add wizard role"
```

### 场景 C：你只改文档
```
分支名: docs/readme-update
commit: "update README"
PR 标题: "Update README"
```

---

## 5.4 你如何判断自己真的掌握了？

如果你能独立完成以下 5 步，就算已经掌握：  
1. 创建分支  
2. 修改文件并提交  
3. 推送分支到 GitHub  
4. 创建 PR  
5. 合并 PR 并删除分支  

你可以现在就练一次：随便改个文档（比如 README），走一遍完整流程。
---

## 6. 常见问题（新手必看）

### 1) `git push` 提示权限问题
- 说明你还没登录 GitHub。
- 建议使用 **GitHub CLI** 或设置 **SSH Key**。

### 2) 文件不应该提交怎么办？
- 把它加到 `.gitignore`
- 然后 `git add .` 再提交

### 3) 不小心提交了敏感信息
- 立刻删除并重新 commit
- 如果已经 push，需要重写历史（后面再学）

---

## 7. 推荐的最小工作流（适合个人）

1. 修改代码
2. `git add .`
3. `git commit -m "xxx"`
4. `git push`

坚持这个流程，习惯会很快养成。

---

## 8. 下一步学习建议

- 学会使用 GitHub Issues（记录需求/BUG）
- 学会 PR Review（多人协作）
- 学会 Git 分支管理（feature/bugfix/hotfix）

---

如果你需要，我可以继续写：
- **GitHub App 配置教程**（给 AI 自动提交 PR 用）
- **GitHub CLI 登录与自动化流程**
- **SSH Key 配置详解**
