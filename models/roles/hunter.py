"""
猎人角色
"""
from typing import List, Dict, Any, Optional

from .base_role import BaseRole, AbilityResult
from ..enums import RoleType, ActionType, DeathReason


class Hunter(BaseRole):
    """猎人角色"""

    def __init__(self):
        super().__init__()
        self._has_shot: bool = False  # 是否已经开过枪
        self._can_shoot: bool = True  # 当前是否可以开枪（被毒死时不能开枪）

    @property
    def role_type(self) -> RoleType:
        return RoleType.HUNTER

    @property
    def has_shot(self) -> bool:
        """是否已经开过枪"""
        return self._has_shot

    @property
    def can_shoot(self) -> bool:
        """当前是否可以开枪"""
        return self._can_shoot and not self._has_shot

    def get_available_actions(self, game_context: Dict[str, Any]) -> List[ActionType]:
        """获取可用行动"""
        actions = []
        phase = game_context.get("phase")

        # 猎人开枪阶段
        if phase == "HUNTER_SHOT" and self.can_shoot:
            actions.append(ActionType.HUNTER_SHOOT)

        return actions

    def get_valid_targets(
        self, action: ActionType, game_context: Dict[str, Any]
    ) -> List[int]:
        """获取有效目标"""
        if action != ActionType.HUNTER_SHOOT:
            return []

        if not self.can_shoot:
            return []

        alive_players = game_context.get("alive_players", [])

        # 猎人可以带走任何存活的玩家
        valid_targets = [p.player_id for p in alive_players]

        return valid_targets

    def execute_ability(
        self,
        action: ActionType,
        target_id: Optional[int],
        game_context: Dict[str, Any],
    ) -> AbilityResult:
        """执行开枪"""
        if action != ActionType.HUNTER_SHOOT:
            return AbilityResult(
                success=False,
                message="猎人只能执行开枪行动",
            )

        if not self.can_shoot:
            if self._has_shot:
                return AbilityResult(
                    success=False,
                    message="猎人已经开过枪了",
                )
            else:
                return AbilityResult(
                    success=False,
                    message="猎人当前无法开枪（可能被毒死）",
                )

        # 猎人可以选择不开枪
        if target_id is None:
            return AbilityResult(
                success=True,
                message="猎人选择不开枪",
                extra_data={"skipped": True},
            )

        valid_targets = self.get_valid_targets(action, game_context)
        if target_id not in valid_targets:
            return AbilityResult(
                success=False,
                message="无效的开枪目标",
            )

        self._has_shot = True
        return AbilityResult(
            success=True,
            message=f"猎人开枪带走 {target_id} 号玩家",
            target_id=target_id,
        )

    def on_death(self, game_context: Dict[str, Any]) -> Optional[ActionType]:
        """死亡时的回调"""
        if not self._player:
            return None

        death_reason = self._player.death_reason

        # 被女巫毒死不能开枪
        if death_reason == DeathReason.WITCH_POISON:
            self._can_shoot = False
            return None

        # 其他死因可以开枪
        if self.can_shoot:
            return ActionType.HUNTER_SHOOT

        return None

    def set_can_shoot(self, can_shoot: bool) -> None:
        """设置是否可以开枪"""
        self._can_shoot = can_shoot

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        data = super().to_dict()
        data["has_shot"] = self._has_shot
        data["can_shoot"] = self._can_shoot
        return data
