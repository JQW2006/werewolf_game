"""
玩家模型定义
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Optional, List, Dict, Any
from datetime import datetime

from .enums import (
    PlayerStatus,
    PlayerType,
    DeathReason,
    RoleType,
    Faction,
    PersonalityType,
)

if TYPE_CHECKING:
    from .roles.base_role import BaseRole


@dataclass
class PlayerAction:
    """玩家行动记录"""
    round_number: int
    phase: str
    action_type: str
    target_id: Optional[int] = None
    result: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "round_number": self.round_number,
            "phase": self.phase,
            "action_type": self.action_type,
            "target_id": self.target_id,
            "result": self.result,
            "timestamp": self.timestamp.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "PlayerAction":
        """从字典创建"""
        data = data.copy()
        if isinstance(data.get("timestamp"), str):
            data["timestamp"] = datetime.fromisoformat(data["timestamp"])
        return cls(**data)


@dataclass
class Player:
    """玩家数据模型"""
    # 基础信息
    player_id: int                   # 玩家ID（座位号，1-11）
    name: str                        # 玩家名称
    player_type: PlayerType          # 玩家类型（人类/AI）

    # 角色信息
    role: Optional[BaseRole] = None  # 角色实例
    role_type: Optional[RoleType] = None  # 角色类型（冗余存储，方便查询）

    # 状态信息
    status: PlayerStatus = PlayerStatus.ALIVE
    death_reason: DeathReason = DeathReason.NONE
    death_round: Optional[int] = None

    # 警长信息
    is_sheriff: bool = False
    vote_weight: float = 1.0         # 票权（警长为1.5）

    # AI相关
    personality: Optional[PersonalityType] = None

    # 行动记录
    actions: List[PlayerAction] = field(default_factory=list)

    # 夜晚状态（每晚重置）
    is_protected: bool = False       # 被守卫守护
    is_targeted_by_wolf: bool = False  # 被狼人选中
    is_saved: bool = False           # 被女巫救了
    is_poisoned: bool = False        # 被女巫毒了

    def __post_init__(self):
        """初始化后处理"""
        if self.role is not None and self.role_type is None:
            self.role_type = self.role.role_type

    @property
    def is_alive(self) -> bool:
        """是否存活"""
        return self.status == PlayerStatus.ALIVE

    @property
    def is_dead(self) -> bool:
        """是否死亡"""
        return self.status == PlayerStatus.DEAD

    @property
    def faction(self) -> Optional[Faction]:
        """获取阵营"""
        if self.role_type:
            return self.role_type.faction
        return None

    @property
    def is_werewolf(self) -> bool:
        """是否是狼人"""
        return self.role_type == RoleType.WEREWOLF

    @property
    def is_villager_faction(self) -> bool:
        """是否是好人阵营"""
        return self.faction == Faction.VILLAGER

    @property
    def is_human(self) -> bool:
        """是否是人类玩家"""
        return self.player_type == PlayerType.HUMAN

    @property
    def is_ai(self) -> bool:
        """是否是AI玩家"""
        return self.player_type == PlayerType.AI

    @property
    def display_name(self) -> str:
        """获取显示名称"""
        sheriff_mark = " 👮" if self.is_sheriff else ""
        status_mark = " 💀" if self.is_dead else ""
        return f"{self.player_id}号 {self.name}{sheriff_mark}{status_mark}"

    def assign_role(self, role: BaseRole) -> None:
        """分配角色"""
        self.role = role
        self.role_type = role.role_type
        role.bind_player(self)

    def kill(self, reason: DeathReason, round_number: int) -> None:
        """杀死玩家"""
        self.status = PlayerStatus.DEAD
        self.death_reason = reason
        self.death_round = round_number
        # 死亡后失去警长身份
        if self.is_sheriff:
            self.is_sheriff = False
            self.vote_weight = 1.0

    def become_sheriff(self) -> None:
        """成为警长"""
        self.is_sheriff = True
        self.vote_weight = 1.5

    def lose_sheriff(self) -> None:
        """失去警长身份"""
        self.is_sheriff = False
        self.vote_weight = 1.0

    def reset_night_status(self) -> None:
        """重置夜晚状态（每晚开始时调用）"""
        self.is_protected = False
        self.is_targeted_by_wolf = False
        self.is_saved = False
        self.is_poisoned = False

    def add_action(self, action: PlayerAction) -> None:
        """添加行动记录"""
        self.actions.append(action)

    def get_actions_in_round(self, round_number: int) -> List[PlayerAction]:
        """获取某轮的行动记录"""
        return [a for a in self.actions if a.round_number == round_number]

    def to_dict(self, include_role: bool = False) -> Dict[str, Any]:
        """转换为字典（用于存档）"""
        data = {
            "player_id": self.player_id,
            "name": self.name,
            "player_type": self.player_type.value,
            "role_type": self.role_type.value if self.role_type else None,
            "status": self.status.value,
            "death_reason": self.death_reason.value,
            "death_round": self.death_round,
            "is_sheriff": self.is_sheriff,
            "vote_weight": self.vote_weight,
            "personality": self.personality.value if self.personality else None,
            "actions": [a.to_dict() for a in self.actions],
        }
        if include_role and self.role:
            data["role_data"] = self.role.to_dict()
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Player":
        """从字典创建玩家"""
        actions = [PlayerAction.from_dict(a) for a in data.get("actions", [])]
        return cls(
            player_id=data["player_id"],
            name=data["name"],
            player_type=PlayerType(data["player_type"]),
            role_type=RoleType(data["role_type"]) if data.get("role_type") else None,
            status=PlayerStatus(data["status"]),
            death_reason=DeathReason(data["death_reason"]),
            death_round=data.get("death_round"),
            is_sheriff=data.get("is_sheriff", False),
            vote_weight=data.get("vote_weight", 1.0),
            personality=PersonalityType(data["personality"]) if data.get("personality") else None,
            actions=actions,
        )

    def __hash__(self) -> int:
        """哈希函数"""
        return hash(self.player_id)

    def __eq__(self, other: object) -> bool:
        """相等比较"""
        if isinstance(other, Player):
            return self.player_id == other.player_id
        return False

    def __repr__(self) -> str:
        """字符串表示"""
        role_name = self.role_type.display_name if self.role_type else "未分配"
        return f"Player({self.player_id}, {self.name}, {role_name}, {self.status.value})"
