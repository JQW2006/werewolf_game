# 血月狼人杀（终端版）

这是一个 11 人（10 个 AI + 1 个真人）的终端狼人杀项目。AI 通过 OpenAI 兼容接口模型生成决策与发言，具备完整的昼夜流程、复盘与记忆系统。

## 特色功能
- 完整标准流程：夜晚行动、白天讨论、投票、遗言、复盘
- AI 记忆与复盘：记录关键发言与事件
- 并行 AI 决策：提高响应效率
- 终端 UI：基于 Rich 组件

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

## 说明与约定
- 本仓库仅包含终端版；Web 端不在当前项目范围内。
- 请勿在仓库中提交任何密钥或私密配置。
