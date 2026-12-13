# 血月狼人杀 · Blood Moon Werewolf

**一张桌子，十名 AI，唯一的真人是你。** 每个 AI 都会记住之前的发言。到了投票时，谁还坚持第一轮的判断？谁在跟着别人改口？

[环境准备](#环境准备)　·　[模型配置](#llm-配置)　·　[多模型同局](#多模型分配示例)　·　[查看游戏引擎](core/game_engine.py)

## 玩一局，再换个视角看一遍

1. **上桌**　完成配置后运行 `python main.py`，选择 `Start New Game`。你和 10 名 AI 一起经历夜间行动、白天讨论、警长竞选和投票。
2. **复盘**　从 `Replay History` 打开已结束的对局。用 `View Round Summary` 回顾某一轮，或用 `View Player Timeline` 追踪同一名玩家前后的说法。
3. **换一组对手**　用兼容 OpenAI 的接口分配不同模型。例如让两个模型各控制 5 名玩家，观察它们如何利用同一轮公开信息。

## 读代码

| 想了解的问题 | 入口 |
| --- | --- |
| AI 如何记住发言、形成对其他玩家的印象？ | [记忆系统](ai/memory/memory_system.py) · [玩家画像](ai/memory/player_profile.py) |
| 谁在什么时候行动？ | [状态机](core/state_machine.py) · [阶段管理](core/phase_manager.py) |
| 如何回看关键回合？ | [回放引擎](replay/replay_engine.py) · [复盘分析](replay/analyzer.py) |

游戏使用 Python 和 Rich 构建终端界面，支持并行 AI 决策。想体验合作推理，也可以试试网页版的[海龟汤](https://github.com/JQW2006/turtle-soup)。

## 环境准备
建议使用 Conda：

```bash
conda create -n ai_werewolf python=3.10 -y
conda activate ai_werewolf
pip install -r requirements.txt
```

## LLM 配置
支持任意 OpenAI 兼容接口模型。配置优先级：环境变量 > `config/settings.yaml`。

### 方式一：编辑 `config/settings.yaml`
```yaml
llm:
  base_url: "https://api.openai.com/v1"
  api_key: ""
  model: "YOUR_MODEL_ID"
  max_tokens: 2048
  temperature: 0.7
  timeout: 60
  max_retries: 3
  use_completion_tokens: true
  model_distribution:
    YOUR_MODEL_ID: 10
```

### 方式二：环境变量覆盖
```bash
export WEREWOLF_LLM_BASE_URL="YOUR_BASE_URL"
export WEREWOLF_LLM_API_KEY="YOUR_API_KEY"
export WEREWOLF_LLM_MODEL="YOUR_MODEL_ID"
export WEREWOLF_LLM_MAX_TOKENS="2048"
export WEREWOLF_LLM_TEMPERATURE="0.7"
export WEREWOLF_LLM_TIMEOUT="60"
export WEREWOLF_LLM_MAX_RETRIES="3"
export WEREWOLF_LLM_USE_COMPLETION_TOKENS="true"
export WEREWOLF_LLM_MODEL_DISTRIBUTION='{"YOUR_MODEL_ID": 10}'
```

### 多模型分配示例
```yaml
llm:
  model_distribution:
    gemini-3-flash: 5
    gemini-3-pro-low: 5
```

> 注意：`model_distribution` 的总数应为 10（对应 10 个 AI 玩家），否则超出部分会使用默认 `model`。

## 运行
```bash
python main.py
```

## 常见问题
### 1. 如何确认配置是否生效？
进入游戏后，在主菜单查看 Settings，会显示当前使用的参数。

### 2. API 代理或第三方兼容服务如何配置？
将 `base_url` 指向你的服务地址，并填写对应 `api_key` 即可。

### 3. 模型必须是 OpenAI 原生吗？
不需要，只要兼容 OpenAI Chat Completions 接口即可。

## 目录结构
```
./
├── main.py           # 入口
├── config/           # 配置（LLM/游戏/AI/UI）
├── core/             # 引擎、阶段管理、状态机
├── ai/               # AI 控制、Prompt、记忆系统
├── human/            # 真人玩家交互
├── ui/               # 终端 UI 组件
├── models/           # 玩家与角色模型
├── replay/           # 复盘回放
├── save/             # 存档
└── data/             # saves/replays 数据目录
```

## 说明与约定
- 本仓库仅包含终端版；Web 端不在当前项目范围内。
- 请勿在仓库中提交任何密钥或私密配置。
