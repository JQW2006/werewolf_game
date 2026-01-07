"""
角色模块初始化
"""
from .base_role import BaseRole, AbilityResult
from .werewolf import Werewolf
from .seer import Seer
from .witch import Witch
from .guard import Guard
from .hunter import Hunter
from .villager import Villager

from models.enums import RoleType


def create_role_from_type(role_type: RoleType) -> BaseRole:
    """
    根据角色类型创建角色实例

    Args:
        role_type: 角色类型

    Returns:
        角色实例
    """
    role_map = {
        RoleType.WEREWOLF: Werewolf,
        RoleType.SEER: Seer,
        RoleType.WITCH: Witch,
        RoleType.GUARD: Guard,
        RoleType.HUNTER: Hunter,
        RoleType.VILLAGER: Villager,
    }

    role_class = role_map.get(role_type)
    if role_class is None:
        raise ValueError(f"未知的角色类型: {role_type}")

    return role_class()


__all__ = [
    "BaseRole",
    "AbilityResult",
    "Werewolf",
    "Seer",
    "Witch",
    "Guard",
    "Hunter",
    "Villager",
    "create_role_from_type",
]
