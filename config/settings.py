"""
全局配置设置
"""
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Any, Optional
import json
import os

import yaml


# 项目根目录
PROJECT_ROOT = Path(__file__).parent.parent
DATA_DIR = PROJECT_ROOT / "data"
SAVES_DIR = DATA_DIR / "saves"
REPLAYS_DIR = DATA_DIR / "replays"
DEFAULT_SETTINGS_PATH = Path(__file__).with_name("settings.yaml")


@dataclass
class LLMConfig:
    """LLM API 配置"""
    base_url: str = "https://api.openai.com/v1"
    api_key: str = ""
    model: str = "gemini-3-flash"  # 默认模型
    max_tokens: int = 2048  # 增大以防止API代理截断
    temperature: float = 0.7
    timeout: int = 60
    max_retries: int = 3
    use_completion_tokens: bool = True  # 使用max_completion_tokens参数解决截断问题

    # 多模型配置：10个AI玩家使用不同模型
    # 5个gemini-3-flash, 5个gemini-3-pro-low
    model_distribution: Dict[str, int] = None

    def __post_init__(self):
        if self.model_distribution is None:
            self.model_distribution = {
                "gemini-3-flash": 5,
                "gemini-3-pro-low": 5,
            }

    def get_model_for_player(self, player_index: int) -> str:
        """
        根据玩家索引获取对应的模型

        Args:
            player_index: 玩家索引（0-9，共10个AI玩家）

        Returns:
            模型名称
        """
        # 构建模型列表
        models = []
        for model, count in self.model_distribution.items():
            models.extend([model] * count)

        # 返回对应索引的模型
        if player_index < len(models):
            return models[player_index]
        return self.model  # 默认模型


@dataclass
class GameConfig:
    """游戏配置"""
    total_players: int = 11
    ai_players: int = 10
    human_players: int = 1

    # 角色配置
    werewolf_count: int = 3
    seer_count: int = 1
    witch_count: int = 1
    guard_count: int = 1
    hunter_count: int = 1
    villager_count: int = 4

    # 警长系统
    enable_sheriff: bool = True
    sheriff_vote_weight: float = 1.5

    # 游戏规则
    witch_can_self_save: bool = True  # 女巫第一晚可以自救
    witch_can_save_and_poison_same_night: bool = False  # 女巫不能同一晚救人又毒人
    guard_can_protect_same_player: bool = False  # 守卫不能连续两晚守同一人

    # 时间配置（秒）
    discussion_time: int = 120
    vote_time: int = 30
    night_action_time: int = 30
    last_words_time: int = 60


@dataclass
class UIConfig:
    """终端UI配置"""
    # 主题颜色
    theme_primary: str = "red"
    theme_secondary: str = "yellow"
    theme_accent: str = "white"
    theme_background: str = "black"

    # 动画效果
    enable_animations: bool = True
    typing_speed: float = 0.03  # 逐字打印速度（秒/字）

    # 布局
    panel_width: int = 80
    message_history_limit: int = 50


@dataclass
class AIConfig:
    """AI配置"""
    # 记忆系统
    short_term_memory_limit: int = 50  # 短期记忆条数
    long_term_memory_limit: int = 200  # 长期记忆条数

    # 决策参数
    decision_randomness: float = 0.1  # 决策随机性

    # 并发配置
    max_concurrent_requests: int = 5


@dataclass
class Settings:
    """全局设置"""
    llm: LLMConfig = field(default_factory=LLMConfig)
    game: GameConfig = field(default_factory=GameConfig)
    ui: UIConfig = field(default_factory=UIConfig)
    ai: AIConfig = field(default_factory=AIConfig)

    # 调试模式
    debug: bool = False
    log_level: str = "INFO"


# 全局设置实例（启动时加载，兼容旧用法）
settings: Optional[Settings] = None


def _load_yaml_config(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    return data if isinstance(data, dict) else {}


def _apply_section(config_obj: Any, data: Dict[str, Any]) -> None:
    for key, value in data.items():
        if hasattr(config_obj, key):
            setattr(config_obj, key, value)


def _apply_llm_env_overrides(llm: LLMConfig) -> None:
    llm.base_url = (
        os.getenv("WEREWOLF_LLM_BASE_URL")
        or os.getenv("OPENAI_BASE_URL")
        or llm.base_url
    )
    llm.api_key = (
        os.getenv("WEREWOLF_LLM_API_KEY")
        or os.getenv("OPENAI_API_KEY")
        or llm.api_key
    )
    llm.model = os.getenv("WEREWOLF_LLM_MODEL") or llm.model

    if os.getenv("WEREWOLF_LLM_MAX_TOKENS"):
        llm.max_tokens = int(os.getenv("WEREWOLF_LLM_MAX_TOKENS", llm.max_tokens))
    if os.getenv("WEREWOLF_LLM_TEMPERATURE"):
        llm.temperature = float(os.getenv("WEREWOLF_LLM_TEMPERATURE", llm.temperature))
    if os.getenv("WEREWOLF_LLM_TIMEOUT"):
        llm.timeout = int(os.getenv("WEREWOLF_LLM_TIMEOUT", llm.timeout))
    if os.getenv("WEREWOLF_LLM_MAX_RETRIES"):
        llm.max_retries = int(os.getenv("WEREWOLF_LLM_MAX_RETRIES", llm.max_retries))
    if os.getenv("WEREWOLF_LLM_USE_COMPLETION_TOKENS"):
        llm.use_completion_tokens = os.getenv(
            "WEREWOLF_LLM_USE_COMPLETION_TOKENS",
            str(llm.use_completion_tokens),
        ).lower() in {"1", "true", "yes", "y"}

    model_distribution_raw = os.getenv("WEREWOLF_LLM_MODEL_DISTRIBUTION")
    if model_distribution_raw:
        try:
            model_distribution = json.loads(model_distribution_raw)
            if isinstance(model_distribution, dict):
                llm.model_distribution = model_distribution
        except json.JSONDecodeError:
            pass


def load_settings(config_path: Optional[Path] = None) -> Settings:
    """加载设置（支持YAML与环境变量覆盖）"""
    settings_obj = Settings()

    path = config_path or Path(
        os.getenv("WEREWOLF_SETTINGS_PATH", DEFAULT_SETTINGS_PATH)
    )
    config_data = _load_yaml_config(path)

    _apply_section(settings_obj.llm, config_data.get("llm", {}))
    _apply_section(settings_obj.game, config_data.get("game", {}))
    _apply_section(settings_obj.ui, config_data.get("ui", {}))
    _apply_section(settings_obj.ai, config_data.get("ai", {}))

    _apply_llm_env_overrides(settings_obj.llm)

    return settings_obj


settings = load_settings()


def get_settings() -> Settings:
    """获取全局设置"""
    global settings
    if settings is None:
        settings = load_settings()
    return settings


def update_settings(**kwargs: Any) -> None:
    """更新设置"""
    global settings
    if settings is None:
        settings = load_settings()
    for key, value in kwargs.items():
        if hasattr(settings, key):
            setattr(settings, key, value)
