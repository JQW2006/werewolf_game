"""
狼人角色
"""
from typing import List, Dict, Any, Optional

from .base_role import BaseRole, AbilityResult
from ..enums import RoleType, ActionType


class Werewolf(BaseRole):
    """狼人角色"""

    def __init__(self):
        super().__init__()
        self._tonight_target: Optional[int] = None  # 今晚狼队的目标

    @property
    def role_type(self) -> RoleType:
        return RoleType.WEREWOLF

    def get_available_actions(self, game_context: Dict[str, Any]) -> List[ActionType]:
        """获取可用行动"""
        actions = []
        phase = game_context.get("phase")

        # 狼人阶段可以杀人
        if phase == "WOLF_ACTION" and self._player and self._player.is_alive:
            actions.append(ActionType.WOLF_KILL)

        return actions

    def get_valid_targets(
        self, action: ActionType, game_context: Dict[str, Any]
    ) -> List[int]:
        """获取有效目标"""
        if action != ActionType.WOLF_KILL:
            return []

        alive_players = game_context.get("alive_players", [])

        # 狼人可以选择任何存活玩家（包括自己和队友，允许自刀）
        valid_targets = [p.player_id for p in alive_players]

        return valid_targets

    def execute_ability(
        self,
        action: ActionType,
        target_id: Optional[int],
        game_context: Dict[str, Any],
    ) -> AbilityResult:
        """执行技能"""
        if action != ActionType.WOLF_KILL:
            return AbilityResult(
                success=False,
                message="狼人只能执行杀人行动",
            )

        if target_id is None:
            return AbilityResult(
                success=False,
                message="必须选择一个目标",
            )

        valid_targets = self.get_valid_targets(action, game_context)
        if target_id not in valid_targets:
            return AbilityResult(
                success=False,
                message="无效的目标",
            )

        self._tonight_target = target_id
        return AbilityResult(
            success=True,
            message=f"狼人选择杀害 {target_id} 号玩家",
            target_id=target_id,
        )

    def get_teammates(self, game_context: Dict[str, Any]) -> List[int]:
        """获取狼人队友ID列表"""
        wolves = game_context.get("werewolves", [])
        if self._player:
            return [w.player_id for w in wolves if w.player_id != self._player.player_id]
        return [w.player_id for w in wolves]

    def on_night_start(self, game_context: Dict[str, Any]) -> None:
        """夜晚开始，重置目标"""
        self._tonight_target = None

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        data = super().to_dict()
        data["tonight_target"] = self._tonight_target
        return data
