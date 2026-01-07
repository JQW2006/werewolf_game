# 血月狼人杀 - AI终端游戏项目计划

## 项目概述

创建一个11人（10个AI + 1个人类）的狼人杀终端游戏，具有美观的终端界面、AI记忆系统、死亡观战模式和游戏复盘功能。

## 技术栈

- **语言**: Python 3.10+
- **LLM**: OpenAI 兼容接口（模型与分配可配置）
- **终端UI**: Rich 库
- **异步**: asyncio
- **环境**: Conda

## 游戏配置

### 角色配置（11人标准局）
| 阵营 | 角色 | 数量 | 技能 |
|------|------|------|------|
| 狼人 | 狼人 | 3 | 每晚选择杀害一人 |
| 好人 | 预言家 | 1 | 每晚查验一人身份 |
| 好人 | 女巫 | 1 | 解药+毒药各1瓶 |
| 好人 | 守卫 | 1 | 每晚守护一人（不能连续守同一人）|
| 好人 | 猎人 | 1 | 死亡时可带走一人 |
| 好人 | 村民 | 4 | 无特殊技能 |

### 关键机制
- ✅ 人类玩家固定11号位置
- ✅ 人类玩家可选择角色
- ✅ 警长机制（首日竞选，1.5票权）
- ✅ 所有投票并行执行（提高效率）
- ✅ 游戏存档功能
- ✅ 死亡观战模式
- ✅ 游戏复盘系统

---

## 项目目录结构

```
./
├── main.py                      # 游戏入口
├── requirements.txt             # 依赖
├── config/
│   ├── __init__.py
│   ├── settings.py              # 全局配置
│   ├── roles.yaml               # 角色配置
│   └── personalities.yaml       # AI性格配置
├── core/
│   ├── __init__.py
│   ├── game_engine.py           # 游戏引擎
│   ├── state_machine.py         # 状态机
│   ├── phase_manager.py         # 阶段管理
│   ├── sheriff_system.py        # 警长系统
│   └── game_record.py           # 游戏记录
├── models/
│   ├── __init__.py
│   ├── player.py                # 玩家模型
│   ├── enums.py                 # 枚举定义
│   └── roles/
│       ├── __init__.py
│       ├── base_role.py         # 角色基类
│       ├── werewolf.py          # 狼人
│       ├── seer.py              # 预言家
│       ├── witch.py             # 女巫
│       ├── hunter.py            # 猎人
│       ├── guard.py             # 守卫
│       └── villager.py          # 村民
├── ai/
│   ├── __init__.py
│   ├── llm_client.py            # LLM封装
│   ├── ai_player.py             # AI控制器
│   ├── prompt_builder.py        # Prompt构建
│   ├── memory/
│   │   ├── __init__.py
│   │   ├── memory_system.py     # 记忆核心
│   │   └── player_profile.py    # 玩家画像
│   └── personalities/
│       ├── __init__.py
│       └── traits.py            # 10种性格
├── human/
│   ├── __init__.py
│   ├── human_player.py          # 人类控制器
│   └── input_handler.py         # 输入处理
├── ui/
│   ├── __init__.py
│   ├── terminal_ui.py           # 终端UI
│   ├── components/
│   │   ├── __init__.py
│   │   ├── header.py            # 标题栏
│   │   ├── player_panel.py      # 玩家面板
│   │   ├── message_box.py       # 消息框
│   │   ├── vote_panel.py        # 投票面板
│   │   └── action_menu.py       # 操作菜单
│   └── spectator_mode.py        # 观战模式
├── replay/
│   ├── __init__.py
│   ├── replay_engine.py         # 复盘引擎
│   └── analyzer.py              # 游戏分析
├── save/
│   ├── __init__.py
│   └── save_manager.py          # 存档管理
├── utils/
│   ├── __init__.py
│   ├── logger.py                # 日志
│   └── async_utils.py           # 异步工具
└── data/
    ├── saves/                   # 存档目录
    └── replays/                 # 复盘记录
```

---

## 实现步骤

### 阶段1: 基础架构（优先级：高）

#### 1.1 环境与配置
- [ ] 创建项目目录结构
- [ ] 创建 `requirements.txt`
- [ ] 创建 `config/settings.py` - API配置、游戏参数
- [ ] 创建 `config/roles.yaml` - 角色技能定义
- [ ] 创建 `config/personalities.yaml` - 10种AI性格

#### 1.2 数据模型
- [ ] `models/enums.py` - 游戏状态、阶段、阵营枚举
- [ ] `models/player.py` - Player数据类
- [ ] `models/roles/base_role.py` - Role抽象基类
- [ ] 实现6个角色类（werewolf, seer, witch, hunter, guard, villager）

#### 1.3 游戏核心
- [ ] `core/state_machine.py` - 游戏状态机
- [ ] `core/phase_manager.py` - 阶段流程管理
- [ ] `core/game_engine.py` - 游戏主引擎

### 阶段2: AI系统（优先级：高）

#### 2.1 LLM集成
- [ ] `ai/llm_client.py` - 封装OpenAI兼容API调用
  ```python
  from openai import OpenAI
  client = OpenAI(
      base_url="YOUR_BASE_URL",
      api_key="YOUR_API_KEY"
  )
  ```

#### 2.2 AI玩家
- [ ] `ai/prompt_builder.py` - 构建决策/发言Prompt
- [ ] `ai/ai_player.py` - AI玩家控制器
- [ ] `ai/personalities/traits.py` - 10种性格定义

#### 2.3 记忆系统
- [ ] `ai/memory/memory_system.py` - 记忆管理核心
- [ ] `ai/memory/player_profile.py` - 玩家画像追踪

### 阶段3: 人类玩家交互（优先级：高）

- [ ] `human/input_handler.py` - 终端输入处理
- [ ] `human/human_player.py` - 人类玩家控制器
- [ ] 实现角色选择界面

### 阶段4: 终端UI（优先级：高）

#### 4.1 UI组件
- [ ] `ui/components/header.py` - 游戏标题栏
- [ ] `ui/components/player_panel.py` - 玩家状态网格
- [ ] `ui/components/message_box.py` - 消息显示
- [ ] `ui/components/vote_panel.py` - 投票界面
- [ ] `ui/components/action_menu.py` - 操作菜单

#### 4.2 主UI控制器
- [ ] `ui/terminal_ui.py` - 整合所有组件
- [ ] 实现发言动画效果（逐字打印）
- [ ] 实现投票动画

### 阶段5: 警长系统（优先级：中）

- [ ] `core/sheriff_system.py` - 警长竞选与传承
  - 首日白天竞选
  - 警长1.5票权
  - 死亡时可传警徽

### 阶段6: 观战与复盘（优先级：中）

#### 6.1 观战模式
- [ ] `ui/spectator_mode.py` - 死亡后的上帝视角
  - 显示所有玩家真实身份
  - 显示夜晚完整行动

#### 6.2 复盘系统
- [ ] `core/game_record.py` - 游戏记录结构
- [ ] `replay/replay_engine.py` - 回放引擎
- [ ] `replay/analyzer.py` - 游戏分析

### 阶段7: 存档系统（优先级：中）

- [ ] `save/save_manager.py` - 存档读写
  - JSON格式存储
  - 保存完整游戏状态
  - 保存AI记忆

### 阶段8: 入口与整合（优先级：高）

- [ ] `main.py` - 游戏主入口
  - 主菜单
  - 新游戏/读取存档
  - 复盘历史游戏

---

## 10种AI性格定义

| 编号 | 类型 | 名称 | 特点 |
|------|------|------|------|
| 1 | ANALYTICAL | 冷静分析师 | 逻辑严谨，数据驱动 |
| 2 | AGGRESSIVE | 激进挑战者 | 强势质问，主导节奏 |
| 3 | CAUTIOUS | 谨慎观望者 | 保守表态，观察为主 |
| 4 | CHARISMATIC | 社交达人 | 善于拉票，建立联盟 |
| 5 | INTUITIVE | 直觉猎手 | 依靠第六感判断 |
| 6 | DECEPTIVE | 迷雾制造者 | 擅长伪装误导 |
| 7 | RIGHTEOUS | 正义使者 | 保护弱者，坚持原则 |
| 8 | CHAOTIC | 混沌搅局者 | 不可预测，制造混乱 |
| 9 | OBSERVER | 沉默观察者 | 少言寡语，一针见血 |
| 10 | EMPATHETIC | 共情大师 | 善解人意，容易被说服 |

---

## 游戏流程状态机

```
INIT → SETUP → ROLE_SELECT → ROLE_ASSIGN → NIGHT_START
                                                ↓
               ┌────────────────────────────────┘
               ↓
    GUARD_ACTION → WOLF_ACTION → WITCH_ACTION → SEER_ACTION
                                                      ↓
                                                NIGHT_END
                                                      ↓
                                                DAY_START
                                                      ↓
                                             DEATH_ANNOUNCE
                                                      ↓
              ┌───────────────────────────────────────┴───────────────────────────────────────┐
              ↓                                       ↓                                       ↓
         (有死亡)                                (无死亡+第一天)                           (无死亡+非第一天)
         LAST_WORDS                              SHERIFF_ELECT*                            DISCUSSION
              ↓                                       ↓                                       ↓
    ┌─────────┴─────────┐                      SHERIFF_SPEECH                                 │
    ↓                   ↓                             ↓                                       │
(猎人可开枪)      (猎人不可开枪)                SHERIFF_VOTE ──────────────────────────────────→│
HUNTER_SHOT             │                             ↓                                       │
    ↓                   │                        DISCUSSION ←─────────────────────────────────┘
    │                   │                             ↓
    │                   │                           VOTE
    │                   │                             ↓
    │                   │                       VOTE_RESULT
    │                   │                             ↓
    │                   │           ┌─────────────────┴─────────────────┐
    │                   │           ↓                                   ↓
    │                   │    (有人被处决)                         (无人被处决/平票)
    │                   │      LAST_WORDS                          CHECK_WIN
    │                   │           ↓                                   ↓
    │                   │     ┌─────┴─────┐                    ┌────────┴────────┐
    │                   │     ↓           ↓                    ↓                 ↓
    │                   │ HUNTER_SHOT  CHECK_WIN           NIGHT_START       GAME_END
    │                   │     ↓           ↓
    │                   │     │    ┌──────┴──────┐
    │                   │     │    ↓             ↓
    │                   │     │ NIGHT_START  GAME_END
    │                   │     │     ↑
    │                   │     └─────┘
    │                   ↓
    │      ┌─────── CHECK_WIN ───────┐
    │      ↓                         ↓
    │  (第一天)                  (非第一天)
    │  SHERIFF_ELECT*            DISCUSSION → (继续白天流程)
    │      ↓
    │  SHERIFF_SPEECH
    │      ↓
    │  SHERIFF_VOTE
    │      ↓
    │  DISCUSSION → (继续白天流程)
    │
    └──────→ CHECK_WIN ─────────────→ NIGHT_START 或 GAME_END
```

*警长竞选仅在第一天的夜晚死亡公告后进行（投票处决后不触发）

### 关键状态转换规则

1. **夜晚死亡后的遗言 → CHECK_WIN**：
   - 如果猎人不能开枪：进入CHECK_WIN
   - CHECK_WIN后，如果是第一天且未进行警长竞选：进入SHERIFF_ELECT
   - CHECK_WIN后，如果非第一天：进入DISCUSSION

2. **投票处决后的遗言 → CHECK_WIN**：
   - 如果猎人不能开枪：直接进入CHECK_WIN
   - CHECK_WIN后：无论第几天，都进入NIGHT_START（不触发警长竞选）

3. **关键上下文变量**：
   - `last_words_from_vote`: 标记遗言是否来自投票处决
   - `check_win_from_death`: 标记CHECK_WIN是否来自死亡事件（用于区分夜晚死亡和投票处决）
   - `sheriff_election_done`: 标记警长竞选是否已完成

---

## 关键技术点

### 1. LLM调用优化
```python
# 使用asyncio并发处理多个AI决策
async def batch_ai_decisions(players, decision_type):
    tasks = [player.make_decision(decision_type) for player in players]
    return await asyncio.gather(*tasks)
```

### 2. 记忆系统核心字段
```python
class MemorySystem:
    short_term: List[MemoryEntry]     # 最近50条
    long_term: List[MemoryEntry]      # 重要记忆长期保存
    player_profiles: Dict[int, Profile]  # 玩家画像（包含完整发言历史）
    known_facts: Dict[str, Any]       # 确定信息
    deductions: List[str]             # 推理结论
```

**记忆系统特点**：
- 玩家画像中保存每个玩家的完整发言记录（`speeches` 列表）
- 通过 `get_all_speeches_summary()` 方法获取所有轮次的发言历史
- AI的上下文中包含历史发言记录，确保不会忘记之前的内容

### 3. 存档数据结构
```python
class GameSave:
    game_id: str
    round_number: int
    phase: str
    players: List[PlayerState]
    ai_memories: Dict[int, MemoryData]
    game_record: GameRecord
```

### 4. 关键机制说明

**预言家查验**：
- 查验结果使用 `"werewolf"` / `"villager"` 编码传递给记忆系统
- 显示时使用中文 `"狼人"` / `"好人"`

**夜晚行动显示**：
- 当神职玩家死亡后，其行动阶段不再显示banner（避免信息泄露）
- 例如：预言家死亡后，夜晚不再打印"预言家行动"的提示

**发言顺序**：
- 没有警长时：按玩家编号从1号开始依次发言
- 有警长时：从警长开始，按编号顺序轮流发言

---

## 依赖列表

```txt
openai>=1.0.0
rich>=13.0.0
prompt-toolkit>=3.0.0
pyyaml>=6.0.0
aiofiles>=23.0.0
loguru>=0.7.0
pydantic>=2.0.0
```

---

## 预期成果

1. **美观终端界面**：使用Rich库实现血月主题UI
2. **智能AI对手**：10个性格各异的AI玩家
3. **完整游戏体验**：标准狼人杀流程 + 警长机制
4. **记忆系统**：AI能记住并利用历史信息
5. **观战模式**：死亡后可继续观看
6. **复盘功能**：回顾完整游戏过程
7. **存档系统**：随时保存/读取进度
8. **终端体验**：稳定易用的终端玩法与复盘能力

---

## 终端版范围

当前仓库仅包含终端版实现，Web端功能将独立开发，不纳入本项目。
