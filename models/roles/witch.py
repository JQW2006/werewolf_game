"""
女巫角色
"""
from typing import List, Dict, Any, Optional

from .base_role import BaseRole, AbilityResult
from ..enums import RoleType, ActionType


class Witch(BaseRole):
    """女巫角色"""

    def __init__(self):
        super().__init__()
        self._has_antidote: bool = True   # 是否还有解药
        self._has_poison: bool = True     # 是否还有毒药
        self._used_antidote_on_self: bool = False  # 是否用解药救过自己

    @property
    def role_type(self) -> RoleType:
        return RoleType.WITCH

    @property
    def has_antidote(self) -> bool:
        """是否还有解药"""
        return self._has_antidote

    @property
    def has_poison(self) -> bool:
        """是否还有毒药"""
        return self._has_poison

    def get_available_actions(self, game_context: Dict[str, Any]) -> List[ActionType]:
        """获取可用行动"""
        actions = []
        phase = game_context.get("phase")

        if phase != "WITCH_ACTION" or not self._player or not self._player.is_alive:
            return actions

        tonight_victim = game_context.get("tonight_victim")  # 今晚被狼人杀的人
        round_number = game_context.get("round_number", 1)
        can_self_save = game_context.get("witch_can_self_save", True)

        # 解药：有解药且今晚有人被杀
        if self._has_antidote and tonight_victim is not None:
            # 检查是否是自己被杀
            if tonight_victim == self._player.player_id:
                # 只有第一晚可以自救（根据配置）
                if can_self_save and round_number == 1:
                    actions.append(ActionType.WITCH_SAVE)
            else:
                actions.append(ActionType.WITCH_SAVE)

        # 毒药：有毒药
        if self._has_poison:
            # 检查是否可以同一晚用两种药
            can_double_use = game_context.get("witch_can_save_and_poison_same_night", False)
            already_used_save = game_context.get("witch_used_save_tonight", False)

            if can_double_use or not already_used_save:
                actions.append(ActionType.WITCH_POISON)

        return actions

    def get_valid_targets(
        self, action: ActionType, game_context: Dict[str, Any]
    ) -> List[int]:
        """获取有效目标"""
        if action == ActionType.WITCH_SAVE:
            # 解药只能救今晚被杀的人
            tonight_victim = game_context.get("tonight_victim")
            if tonight_victim is not None:
                return [tonight_victim]
            return []

        elif action == ActionType.WITCH_POISON:
            # 毒药可以毒任何存活的人（包括自己，虽然很蠢）
            alive_players = game_context.get("alive_players", [])
            tonight_victim = game_context.get("tonight_victim")

            # 不能毒今晚已经被狼杀的人
            valid_targets = [
                p.player_id for p in alive_players
                if p.player_id != tonight_victim
            ]
            return valid_targets

        return []

    def execute_ability(
        self,
        action: ActionType,
        target_id: Optional[int],
        game_context: Dict[str, Any],
    ) -> AbilityResult:
        """执行技能"""
        if action == ActionType.WITCH_SAVE:
            return self._use_antidote(target_id, game_context)
        elif action == ActionType.WITCH_POISON:
            return self._use_poison(target_id, game_context)
        else:
            return AbilityResult(
                success=False,
                message="女巫只能使用解药或毒药",
            )

    def _use_antidote(
        self, target_id: Optional[int], game_context: Dict[str, Any]
    ) -> AbilityResult:
        """使用解药"""
        if not self._has_antidote:
            return AbilityResult(
                success=False,
                message="解药已经用完了",
            )

        tonight_victim = game_context.get("tonight_victim")
        if tonight_victim is None:
            return AbilityResult(
                success=False,
                message="今晚没有人被狼人杀害",
            )

        if target_id != tonight_victim:
            return AbilityResult(
                success=False,
                message="只能救今晚被狼人杀害的玩家",
            )

        # 检查自救限制
        if self._player and target_id == self._player.player_id:
            round_number = game_context.get("round_number", 1)
            can_self_save = game_context.get("witch_can_self_save", True)
            if not can_self_save or round_number > 1:
                return AbilityResult(
                    success=False,
                    message="女巫不能自救" if not can_self_save else "只有第一晚可以自救",
                )
            self._used_antidote_on_self = True

        self._has_antidote = False
        return AbilityResult(
            success=True,
            message=f"女巫使用解药救了 {target_id} 号玩家",
            target_id=target_id,
            extra_data={"action": "save"},
        )

    def _use_poison(
        self, target_id: Optional[int], game_context: Dict[str, Any]
    ) -> AbilityResult:
        """使用毒药"""
        if not self._has_poison:
            return AbilityResult(
                success=False,
                message="毒药已经用完了",
            )

        if target_id is None:
            return AbilityResult(
                success=False,
                message="必须选择一个毒杀目标",
            )

        valid_targets = self.get_valid_targets(ActionType.WITCH_POISON, game_context)
        if target_id not in valid_targets:
            return AbilityResult(
                success=False,
                message="无效的毒杀目标",
            )

        self._has_poison = False
        return AbilityResult(
            success=True,
            message=f"女巫使用毒药毒杀 {target_id} 号玩家",
            target_id=target_id,
            extra_data={"action": "poison"},
        )

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        data = super().to_dict()
        data["has_antidote"] = self._has_antidote
        data["has_poison"] = self._has_poison
        data["used_antidote_on_self"] = self._used_antidote_on_self
        return data
