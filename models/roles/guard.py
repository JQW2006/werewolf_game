"""
守卫角色
"""
from typing import List, Dict, Any, Optional

from .base_role import BaseRole, AbilityResult
from ..enums import RoleType, ActionType


class Guard(BaseRole):
    """守卫角色"""

    def __init__(self):
        super().__init__()
        self._last_protected: Optional[int] = None  # 上一晚守护的玩家ID

    @property
    def role_type(self) -> RoleType:
        return RoleType.GUARD

    @property
    def last_protected(self) -> Optional[int]:
        """获取上一晚守护的玩家"""
        return self._last_protected

    def get_available_actions(self, game_context: Dict[str, Any]) -> List[ActionType]:
        """获取可用行动"""
        actions = []
        phase = game_context.get("phase")

        # 守卫阶段可以守护
        if phase == "GUARD_ACTION" and self._player and self._player.is_alive:
            actions.append(ActionType.GUARD_PROTECT)

        return actions

    def get_valid_targets(
        self, action: ActionType, game_context: Dict[str, Any]
    ) -> List[int]:
        """获取有效目标"""
        if action != ActionType.GUARD_PROTECT:
            return []

        alive_players = game_context.get("alive_players", [])
        can_protect_same = game_context.get("guard_can_protect_same_player", False)

        valid_targets = []
        for p in alive_players:
            # 不能连续两晚守同一个人（除非配置允许）
            if not can_protect_same and p.player_id == self._last_protected:
                continue
            valid_targets.append(p.player_id)

        return valid_targets

    def execute_ability(
        self,
        action: ActionType,
        target_id: Optional[int],
        game_context: Dict[str, Any],
    ) -> AbilityResult:
        """执行守护"""
        if action != ActionType.GUARD_PROTECT:
            return AbilityResult(
                success=False,
                message="守卫只能执行守护行动",
            )

        # 守卫可以选择不守护任何人
        if target_id is None:
            self._last_protected = None
            return AbilityResult(
                success=True,
                message="守卫今晚选择不守护任何人",
                extra_data={"skipped": True},
            )

        valid_targets = self.get_valid_targets(action, game_context)
        if target_id not in valid_targets:
            # 检查是否是因为连续守护同一人
            if target_id == self._last_protected:
                return AbilityResult(
                    success=False,
                    message="不能连续两晚守护同一个人",
                )
            return AbilityResult(
                success=False,
                message="无效的守护目标",
            )

        self._last_protected = target_id
        return AbilityResult(
            success=True,
            message=f"守卫守护 {target_id} 号玩家",
            target_id=target_id,
        )

    def on_night_start(self, game_context: Dict[str, Any]) -> None:
        """夜晚开始时的回调"""
        # 记录上一晚守护的人在 execute_ability 中更新
        pass

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        data = super().to_dict()
        data["last_protected"] = self._last_protected
        return data
