"""
预言家角色
"""
from typing import List, Dict, Any, Optional

from .base_role import BaseRole, AbilityResult
from ..enums import RoleType, ActionType, Faction


class Seer(BaseRole):
    """预言家角色"""

    def __init__(self):
        super().__init__()
        self._check_history: Dict[int, bool] = {}  # 查验历史：玩家ID -> 是否是狼人

    @property
    def role_type(self) -> RoleType:
        return RoleType.SEER

    @property
    def check_history(self) -> Dict[int, bool]:
        """获取查验历史"""
        return self._check_history.copy()

    def get_available_actions(self, game_context: Dict[str, Any]) -> List[ActionType]:
        """获取可用行动"""
        actions = []
        phase = game_context.get("phase")

        # 预言家阶段可以查验
        if phase == "SEER_ACTION" and self._player and self._player.is_alive:
            actions.append(ActionType.SEER_CHECK)

        return actions

    def get_valid_targets(
        self, action: ActionType, game_context: Dict[str, Any]
    ) -> List[int]:
        """获取有效目标"""
        if action != ActionType.SEER_CHECK:
            return []

        alive_players = game_context.get("alive_players", [])

        # 预言家不能查验自己，可以重复查验同一人（虽然没意义）
        valid_targets = []
        for p in alive_players:
            if self._player and p.player_id != self._player.player_id:
                valid_targets.append(p.player_id)

        return valid_targets

    def execute_ability(
        self,
        action: ActionType,
        target_id: Optional[int],
        game_context: Dict[str, Any],
    ) -> AbilityResult:
        """执行查验"""
        if action != ActionType.SEER_CHECK:
            return AbilityResult(
                success=False,
                message="预言家只能执行查验行动",
            )

        if target_id is None:
            return AbilityResult(
                success=False,
                message="必须选择一个查验目标",
            )

        valid_targets = self.get_valid_targets(action, game_context)
        if target_id not in valid_targets:
            return AbilityResult(
                success=False,
                message="无效的查验目标",
            )

        # 获取目标玩家
        all_players = game_context.get("all_players", {})
        target_player = all_players.get(target_id)

        if target_player is None:
            return AbilityResult(
                success=False,
                message="找不到目标玩家",
            )

        # 查验结果
        is_werewolf = target_player.faction == Faction.WEREWOLF
        self._check_history[target_id] = is_werewolf

        result_text = "狼人" if is_werewolf else "好人"
        return AbilityResult(
            success=True,
            message=f"查验结果：{target_id} 号玩家是 {result_text}",
            target_id=target_id,
            extra_data={"is_werewolf": is_werewolf},
        )

    def has_checked(self, player_id: int) -> bool:
        """是否查验过某玩家"""
        return player_id in self._check_history

    def get_check_result(self, player_id: int) -> Optional[bool]:
        """获取某玩家的查验结果"""
        return self._check_history.get(player_id)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        data = super().to_dict()
        data["check_history"] = self._check_history.copy()
        return data
