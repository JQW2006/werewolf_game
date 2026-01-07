"""
角色基类
"""
from __future__ import annotations
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Optional, List, Dict, Any

from ..enums import RoleType, Faction, ActionType

if TYPE_CHECKING:
    from ..player import Player


@dataclass
class AbilityResult:
    """技能结果"""
    success: bool
    message: str
    target_id: Optional[int] = None
    extra_data: Dict[str, Any] = field(default_factory=dict)


class BaseRole(ABC):
    """角色基类"""

    def __init__(self):
        self._player: Optional[Player] = None

    @property
    @abstractmethod
    def role_type(self) -> RoleType:
        """角色类型"""
        pass

    @property
    def name(self) -> str:
        """角色名称"""
        return self.role_type.display_name

    @property
    def faction(self) -> Faction:
        """阵营"""
        return self.role_type.faction

    @property
    def is_werewolf(self) -> bool:
        """是否是狼人"""
        return self.faction == Faction.WEREWOLF

    @property
    def is_villager_faction(self) -> bool:
        """是否是好人阵营"""
        return self.faction == Faction.VILLAGER

    @property
    def player(self) -> Optional[Player]:
        """获取绑定的玩家"""
        return self._player

    def bind_player(self, player: Player) -> None:
        """绑定玩家"""
        self._player = player

    @abstractmethod
    def get_available_actions(self, game_context: Dict[str, Any]) -> List[ActionType]:
        """
        获取当前可用的行动列表

        Args:
            game_context: 游戏上下文，包含当前阶段、存活玩家等信息

        Returns:
            可用的行动类型列表
        """
        pass

    @abstractmethod
    def get_valid_targets(
        self, action: ActionType, game_context: Dict[str, Any]
    ) -> List[int]:
        """
        获取某个行动的有效目标

        Args:
            action: 行动类型
            game_context: 游戏上下文

        Returns:
            有效目标玩家ID列表
        """
        pass

    @abstractmethod
    def execute_ability(
        self,
        action: ActionType,
        target_id: Optional[int],
        game_context: Dict[str, Any],
    ) -> AbilityResult:
        """
        执行技能

        Args:
            action: 行动类型
            target_id: 目标玩家ID
            game_context: 游戏上下文

        Returns:
            技能执行结果
        """
        pass

    def on_night_start(self, game_context: Dict[str, Any]) -> None:
        """夜晚开始时的回调"""
        pass

    def on_night_end(self, game_context: Dict[str, Any]) -> None:
        """夜晚结束时的回调"""
        pass

    def on_day_start(self, game_context: Dict[str, Any]) -> None:
        """白天开始时的回调"""
        pass

    def on_death(self, game_context: Dict[str, Any]) -> Optional[ActionType]:
        """
        死亡时的回调

        Returns:
            如果死亡时有特殊行动（如猎人开枪），返回行动类型
        """
        return None

    def can_perform_action(
        self, action: ActionType, game_context: Dict[str, Any]
    ) -> bool:
        """检查是否可以执行某个行动"""
        return action in self.get_available_actions(game_context)

    def get_role_info(self) -> Dict[str, Any]:
        """获取角色信息（用于显示）"""
        return {
            "role_type": self.role_type.value,
            "name": self.name,
            "faction": self.faction.value,
            "faction_name": self.faction.display_name,
        }

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典（用于存档）"""
        return {
            "role_type": self.role_type.value,
        }

    def __repr__(self) -> str:
        player_info = f", player={self._player.player_id}" if self._player else ""
        return f"{self.__class__.__name__}({self.name}{player_info})"
