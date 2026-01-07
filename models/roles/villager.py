"""
村民角色
"""
from typing import List, Dict, Any, Optional

from .base_role import BaseRole, AbilityResult
from ..enums import RoleType, ActionType


class Villager(BaseRole):
    """村民角色 - 没有特殊技能"""

    @property
    def role_type(self) -> RoleType:
        return RoleType.VILLAGER

    def get_available_actions(self, game_context: Dict[str, Any]) -> List[ActionType]:
        """村民没有特殊行动"""
        return []

    def get_valid_targets(
        self, action: ActionType, game_context: Dict[str, Any]
    ) -> List[int]:
        """村民没有需要选择目标的行动"""
        return []

    def execute_ability(
        self,
        action: ActionType,
        target_id: Optional[int],
        game_context: Dict[str, Any],
    ) -> AbilityResult:
        """村民没有技能可执行"""
        return AbilityResult(
            success=False,
            message="村民没有特殊技能",
        )
