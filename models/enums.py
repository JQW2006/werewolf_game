"""
游戏枚举定义
"""
from enum import Enum, auto


class GamePhase(Enum):
    """游戏阶段"""
    # 初始化阶段
    INIT = auto()                    # 游戏初始化
    SETUP = auto()                   # 游戏设置
    ROLE_SELECT = auto()             # 角色选择（人类玩家）
    ROLE_ASSIGN = auto()             # 角色分配

    # 夜晚阶段
    NIGHT_START = auto()             # 夜晚开始
    GUARD_ACTION = auto()            # 守卫行动
    WOLF_ACTION = auto()             # 狼人行动
    WITCH_ACTION = auto()            # 女巫行动
    SEER_ACTION = auto()             # 预言家行动
    NIGHT_END = auto()               # 夜晚结束

    # 白天阶段
    DAY_START = auto()               # 白天开始
    DEATH_ANNOUNCE = auto()          # 死亡公告
    LAST_WORDS = auto()              # 遗言环节
    HUNTER_SHOT = auto()             # 猎人开枪
    SHERIFF_ELECT = auto()           # 警长竞选（仅第一天）
    SHERIFF_SPEECH = auto()          # 警长竞选发言
    SHERIFF_VOTE = auto()            # 警长投票
    DISCUSSION = auto()              # 自由讨论
    VOTE = auto()                    # 投票环节
    VOTE_RESULT = auto()             # 投票结果

    # 游戏结束
    CHECK_WIN = auto()               # 检查胜利条件
    GAME_END = auto()                # 游戏结束
    REPLAY = auto()                  # 复盘


class GameState(Enum):
    """游戏状态"""
    NOT_STARTED = auto()             # 未开始
    RUNNING = auto()                 # 进行中
    PAUSED = auto()                  # 暂停
    FINISHED = auto()                # 已结束


class Faction(Enum):
    """阵营"""
    WEREWOLF = "werewolf"            # 狼人阵营
    VILLAGER = "villager"            # 好人阵营（包括神职和村民）

    @property
    def display_name(self) -> str:
        """获取显示名称"""
        names = {
            Faction.WEREWOLF: "狼人阵营",
            Faction.VILLAGER: "好人阵营",
        }
        return names.get(self, self.value)

    @property
    def color(self) -> str:
        """获取阵营颜色"""
        colors = {
            Faction.WEREWOLF: "red",
            Faction.VILLAGER: "green",
        }
        return colors.get(self, "white")


class RoleType(Enum):
    """角色类型"""
    WEREWOLF = "werewolf"            # 狼人
    SEER = "seer"                    # 预言家
    WITCH = "witch"                  # 女巫
    GUARD = "guard"                  # 守卫
    HUNTER = "hunter"                # 猎人
    VILLAGER = "villager"            # 村民

    @property
    def display_name(self) -> str:
        """获取角色中文名"""
        names = {
            RoleType.WEREWOLF: "狼人",
            RoleType.SEER: "预言家",
            RoleType.WITCH: "女巫",
            RoleType.GUARD: "守卫",
            RoleType.HUNTER: "猎人",
            RoleType.VILLAGER: "村民",
        }
        return names.get(self, self.value)

    @property
    def faction(self) -> Faction:
        """获取角色阵营"""
        if self == RoleType.WEREWOLF:
            return Faction.WEREWOLF
        return Faction.VILLAGER

    @property
    def is_special(self) -> bool:
        """是否为神职"""
        return self in [RoleType.SEER, RoleType.WITCH, RoleType.GUARD, RoleType.HUNTER]


class PlayerStatus(Enum):
    """玩家状态"""
    ALIVE = "alive"                  # 存活
    DEAD = "dead"                    # 死亡
    DYING = "dying"                  # 濒死（被狼人杀，等待女巫救援）

    @property
    def display_name(self) -> str:
        """获取状态显示名称"""
        names = {
            PlayerStatus.ALIVE: "存活",
            PlayerStatus.DEAD: "死亡",
            PlayerStatus.DYING: "濒死",
        }
        return names.get(self, self.value)


class DeathReason(Enum):
    """死亡原因"""
    WOLF_KILL = "wolf_kill"          # 被狼人杀死
    VOTE_OUT = "vote_out"            # 被投票出局
    WITCH_POISON = "witch_poison"    # 被女巫毒死
    HUNTER_SHOT = "hunter_shot"      # 被猎人带走
    NONE = "none"                    # 未死亡

    @property
    def display_name(self) -> str:
        """获取死因显示名称"""
        names = {
            DeathReason.WOLF_KILL: "被狼人杀害",
            DeathReason.VOTE_OUT: "被投票出局",
            DeathReason.WITCH_POISON: "被女巫毒杀",
            DeathReason.HUNTER_SHOT: "被猎人击杀",
            DeathReason.NONE: "未死亡",
        }
        return names.get(self, self.value)

    @property
    def can_hunter_shoot(self) -> bool:
        """猎人死于此原因时是否可以开枪"""
        # 被女巫毒死不能开枪
        return self != DeathReason.WITCH_POISON


class ActionType(Enum):
    """行动类型"""
    # 夜晚行动
    WOLF_KILL = "wolf_kill"          # 狼人杀人
    SEER_CHECK = "seer_check"        # 预言家查验
    WITCH_SAVE = "witch_save"        # 女巫救人
    WITCH_POISON = "witch_poison"    # 女巫毒人
    GUARD_PROTECT = "guard_protect"  # 守卫守护

    # 白天行动
    VOTE = "vote"                    # 投票
    SPEAK = "speak"                  # 发言
    HUNTER_SHOOT = "hunter_shoot"    # 猎人开枪
    SHERIFF_TRANSFER = "sheriff_transfer"  # 警徽移交

    # 警长竞选
    SHERIFF_RUN = "sheriff_run"      # 参与竞选
    SHERIFF_QUIT = "sheriff_quit"    # 退出竞选
    SHERIFF_VOTE = "sheriff_vote"    # 警长投票

    @property
    def display_name(self) -> str:
        """获取行动显示名称"""
        names = {
            ActionType.WOLF_KILL: "杀人",
            ActionType.SEER_CHECK: "查验",
            ActionType.WITCH_SAVE: "救人",
            ActionType.WITCH_POISON: "毒人",
            ActionType.GUARD_PROTECT: "守护",
            ActionType.VOTE: "投票",
            ActionType.SPEAK: "发言",
            ActionType.HUNTER_SHOOT: "开枪",
            ActionType.SHERIFF_TRANSFER: "移交警徽",
            ActionType.SHERIFF_RUN: "参与竞选",
            ActionType.SHERIFF_QUIT: "退出竞选",
            ActionType.SHERIFF_VOTE: "警长投票",
        }
        return names.get(self, self.value)


class VoteResult(Enum):
    """投票结果"""
    EXECUTED = "executed"            # 有人被处决
    TIE = "tie"                      # 平票
    NO_VOTE = "no_vote"              # 无人投票
    SKIP = "skip"                    # 跳过投票


class WinCondition(Enum):
    """胜利条件"""
    WEREWOLF_WIN = "werewolf_win"    # 狼人胜利
    VILLAGER_WIN = "villager_win"   # 好人胜利
    NONE = "none"                    # 未结束

    @property
    def display_name(self) -> str:
        """获取胜利条件显示名称"""
        names = {
            WinCondition.WEREWOLF_WIN: "狼人阵营胜利",
            WinCondition.VILLAGER_WIN: "好人阵营胜利",
            WinCondition.NONE: "游戏继续",
        }
        return names.get(self, self.value)


class PersonalityType(Enum):
    """AI性格类型"""
    ANALYTICAL = "analytical"        # 冷静分析师
    AGGRESSIVE = "aggressive"        # 激进挑战者
    CAUTIOUS = "cautious"            # 谨慎观望者
    CHARISMATIC = "charismatic"      # 社交达人
    INTUITIVE = "intuitive"          # 直觉猎手
    DECEPTIVE = "deceptive"          # 迷雾制造者
    RIGHTEOUS = "righteous"          # 正义使者
    CHAOTIC = "chaotic"              # 混沌搅局者
    OBSERVER = "observer"            # 沉默观察者
    EMPATHETIC = "empathetic"        # 共情大师

    @property
    def display_name(self) -> str:
        """获取性格中文名"""
        names = {
            PersonalityType.ANALYTICAL: "冷静分析师",
            PersonalityType.AGGRESSIVE: "激进挑战者",
            PersonalityType.CAUTIOUS: "谨慎观望者",
            PersonalityType.CHARISMATIC: "社交达人",
            PersonalityType.INTUITIVE: "直觉猎手",
            PersonalityType.DECEPTIVE: "迷雾制造者",
            PersonalityType.RIGHTEOUS: "正义使者",
            PersonalityType.CHAOTIC: "混沌搅局者",
            PersonalityType.OBSERVER: "沉默观察者",
            PersonalityType.EMPATHETIC: "共情大师",
        }
        return names.get(self, self.value)


class PlayerType(Enum):
    """玩家类型"""
    HUMAN = "human"                  # 人类玩家
    AI = "ai"                        # AI玩家
