"""
人类玩家控制器
处理人类玩家的所有交互逻辑
"""
from __future__ import annotations
from typing import TYPE_CHECKING, Optional, List, Dict, Any
from dataclasses import dataclass, field
import asyncio

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from models.enums import (
    RoleType,
    GamePhase,
    ActionType,
    DeathReason,
)
from .input_handler import InputHandler, InputOption, get_input_handler

if TYPE_CHECKING:
    from models.player import Player
    from core.state_machine import GameStateMachine


@dataclass
class HumanAction:
    """人类玩家行动结果"""
    action_type: ActionType
    target_id: Optional[int] = None
    data: Dict[str, Any] = field(default_factory=dict)


class HumanPlayer:
    """
    人类玩家控制器

    负责处理人类玩家的所有交互：
    - 角色选择
    - 夜晚行动
    - 白天发言和投票
    - 技能使用
    """

    def __init__(
        self,
        console: Optional[Console] = None,
        input_handler: Optional[InputHandler] = None,
    ):
        self.console = console or Console()
        self.input_handler = input_handler or get_input_handler()

        self._player: Optional[Player] = None
        self._game_context: Dict[str, Any] = {}

    @property
    def player(self) -> Optional[Player]:
        """获取玩家实例"""
        return self._player

    def bind_player(self, player: Player) -> None:
        """绑定玩家实例"""
        self._player = player

    def set_context(self, key: str, value: Any) -> None:
        """设置游戏上下文"""
        self._game_context[key] = value

    def get_context(self, key: str, default: Any = None) -> Any:
        """获取游戏上下文"""
        return self._game_context.get(key, default)

    # ========== 角色选择 ==========

    async def select_role(
        self,
        available_roles: List[RoleType],
    ) -> RoleType:
        """
        选择角色

        Args:
            available_roles: 可选角色列表

        Returns:
            选择的角色类型
        """
        self.console.print(Panel(
            "[bold]欢迎来到血月狼人杀！[/bold]\n\n"
            "你可以选择想要扮演的角色，\n"
            "或者让系统随机分配。",
            title="角色选择",
            border_style="red",
        ))

        # 构建选项
        options = []
        for role in available_roles:
            desc = self._get_role_description(role)
            options.append(InputOption(
                value=role,
                label=role.display_name,
                description=desc,
            ))

        options.append(InputOption(
            value=None,
            label="随机分配",
            shortcut="r",
            description="让系统随机给你分配一个角色",
        ))

        result = await self.input_handler.get_choice(
            "请选择你想要扮演的角色:",
            options,
        )

        if result is None:
            # 随机选择
            import random
            result = random.choice(available_roles)
            self.console.print(f"[yellow]系统为你随机分配了角色：{result.display_name}[/yellow]")

        return result

    def _get_role_description(self, role: RoleType) -> str:
        """获取角色描述"""
        descriptions = {
            RoleType.WEREWOLF: "夜晚与同伴杀人，白天伪装成好人",
            RoleType.SEER: "每晚可查验一人的身份",
            RoleType.WITCH: "拥有解药和毒药各一瓶",
            RoleType.GUARD: "每晚可守护一人免受狼人袭击",
            RoleType.HUNTER: "死亡时可带走一人",
            RoleType.VILLAGER: "没有特殊技能，依靠分析投票",
        }
        return descriptions.get(role, "")

    # ========== 夜晚行动 ==========

    async def night_action(
        self,
        phase: GamePhase,
        players: List[Player],
        extra_info: Dict[str, Any] = None,
    ) -> Optional[HumanAction]:
        """
        夜晚行动

        Args:
            phase: 当前阶段
            players: 所有玩家列表
            extra_info: 额外信息

        Returns:
            行动结果
        """
        extra_info = extra_info or {}

        if not self._player or not self._player.role:
            return None

        role_type = self._player.role_type

        # 根据阶段和角色处理行动
        if phase == GamePhase.WOLF_ACTION and role_type == RoleType.WEREWOLF:
            return await self._wolf_action(players, extra_info)
        elif phase == GamePhase.SEER_ACTION and role_type == RoleType.SEER:
            return await self._seer_action(players)
        elif phase == GamePhase.WITCH_ACTION and role_type == RoleType.WITCH:
            return await self._witch_action(players, extra_info)
        elif phase == GamePhase.GUARD_ACTION and role_type == RoleType.GUARD:
            return await self._guard_action(players, extra_info)

        return None

    async def _wolf_action(
        self,
        players: List[Player],
        extra_info: Dict[str, Any],
    ) -> HumanAction:
        """狼人行动 - 选择杀人目标"""
        teammates = extra_info.get("wolf_teammates", [])

        self.console.print(Panel(
            "[bold red]狼人夜晚行动[/bold red]\n\n"
            f"你的狼人同伴: {', '.join(str(t) + '号' for t in teammates) if teammates else '无'}\n\n"
            "请选择今晚的击杀目标。\n"
            "[dim]提示: 你可以选择任何存活玩家，包括自刀[/dim]",
            title="🐺 狼人行动",
            border_style="red",
        ))

        # 可以选择任何存活玩家（包括自刀）
        target_id = await self.input_handler.get_player_selection(
            "选择击杀目标:",
            [p for p in players if p.is_alive],
            allow_skip=False,
        )

        return HumanAction(
            action_type=ActionType.WOLF_KILL,
            target_id=target_id,
        )

    async def _seer_action(
        self,
        players: List[Player],
    ) -> HumanAction:
        """预言家行动 - 选择查验目标"""
        self.console.print(Panel(
            "[bold blue]预言家夜晚行动[/bold blue]\n\n"
            "你可以查验一名玩家的身份，\n"
            "了解他是好人还是狼人。",
            title="🔮 预言家行动",
            border_style="blue",
        ))

        # 只能选择存活的其他玩家
        target_id = await self.input_handler.get_player_selection(
            "选择查验目标:",
            [p for p in players if p.is_alive and p.player_id != self._player.player_id],
            allow_skip=False,
        )

        return HumanAction(
            action_type=ActionType.SEER_CHECK,
            target_id=target_id,
        )

    async def _witch_action(
        self,
        players: List[Player],
        extra_info: Dict[str, Any],
    ) -> HumanAction:
        """女巫行动 - 使用药水"""
        has_save_potion = extra_info.get("has_save_potion", True)
        has_poison_potion = extra_info.get("has_poison_potion", True)
        killed_player_id = extra_info.get("killed_player_id")
        can_self_save = extra_info.get("can_self_save", True)

        # 显示状态
        potion_status = []
        if has_save_potion:
            potion_status.append("[green]解药: 可用[/green]")
        else:
            potion_status.append("[dim]解药: 已用[/dim]")
        if has_poison_potion:
            potion_status.append("[red]毒药: 可用[/red]")
        else:
            potion_status.append("[dim]毒药: 已用[/dim]")

        killed_info = ""
        if killed_player_id:
            killed_info = f"\n今晚 {killed_player_id}号 被狼人杀害了！"

        self.console.print(Panel(
            "[bold magenta]女巫夜晚行动[/bold magenta]\n\n"
            f"药水状态: {' | '.join(potion_status)}"
            f"{killed_info}",
            title="🧪 女巫行动",
            border_style="magenta",
        ))

        action_data = {
            "save_target": None,
            "poison_target": None,
        }

        # 是否使用解药
        if has_save_potion and killed_player_id:
            is_self = killed_player_id == self._player.player_id
            if is_self and not can_self_save:
                self.console.print("[dim]你不能自救[/dim]")
            else:
                if await self.input_handler.confirm(
                    f"是否使用解药救 {killed_player_id}号?",
                    default=False,
                ):
                    action_data["save_target"] = killed_player_id
                    return HumanAction(
                        action_type=ActionType.WITCH_SAVE,
                        target_id=killed_player_id,
                        data=action_data,
                    )

        # 是否使用毒药
        if has_poison_potion:
            if await self.input_handler.confirm("是否使用毒药?", default=False):
                target_id = await self.input_handler.get_player_selection(
                    "选择毒杀目标:",
                    [p for p in players if p.is_alive and p.player_id != self._player.player_id],
                    allow_skip=True,
                )
                if target_id:
                    action_data["poison_target"] = target_id
                    return HumanAction(
                        action_type=ActionType.WITCH_POISON,
                        target_id=target_id,
                        data=action_data,
                    )

        # 不使用任何药水
        return HumanAction(
            action_type=ActionType.WITCH_SAVE,  # 标记为救人行动但目标为空表示不使用
            target_id=None,
            data=action_data,
        )

    async def _guard_action(
        self,
        players: List[Player],
        extra_info: Dict[str, Any],
    ) -> HumanAction:
        """守卫行动 - 选择守护目标"""
        last_protected = extra_info.get("last_protected_id")

        exclude_ids = []
        if last_protected:
            exclude_ids.append(last_protected)

        protected_info = ""
        if last_protected:
            protected_info = f"\n[dim]昨晚守护了 {last_protected} 号，今晚不能再守同一人[/dim]"

        self.console.print(Panel(
            "[bold cyan]守卫夜晚行动[/bold cyan]\n\n"
            "你可以守护一名玩家，\n"
            "使其今晚免受狼人的袭击。"
            f"{protected_info}",
            title="🛡️ 守卫行动",
            border_style="cyan",
        ))

        target_id = await self.input_handler.get_player_selection(
            "选择守护目标:",
            [p for p in players if p.is_alive],
            exclude_ids=exclude_ids,
            allow_skip=True,
        )

        return HumanAction(
            action_type=ActionType.GUARD_PROTECT,
            target_id=target_id,
        )

    # ========== 猎人开枪 ==========

    async def hunter_shot(
        self,
        players: List[Player],
        death_reason: DeathReason,
    ) -> Optional[int]:
        """
        猎人开枪

        Args:
            players: 所有玩家列表
            death_reason: 死亡原因

        Returns:
            带走的玩家ID
        """
        if death_reason == DeathReason.WITCH_POISON:
            self.console.print(Panel(
                "[yellow]你被女巫毒死了，无法开枪！[/yellow]",
                title="💀 猎人之死",
                border_style="red",
            ))
            return None

        self.console.print(Panel(
            "[bold yellow]你被杀死了！[/bold yellow]\n\n"
            "作为猎人，你可以选择带走一名玩家！\n"
            "或者选择不开枪。",
            title="🔫 猎人技能",
            border_style="yellow",
        ))

        target_id = await self.input_handler.get_player_selection(
            "选择要带走的玩家:",
            [p for p in players if p.is_alive and p.player_id != self._player.player_id],
            allow_skip=True,
        )

        if target_id:
            self.console.print(f"[yellow]你开枪带走了 {target_id}号！[/yellow]")

        return target_id

    # ========== 白天发言 ==========

    async def make_speech(
        self,
        round_number: int,
        speech_order: int,
        total_speakers: int,
        prompt_text: str = None,
    ) -> str:
        """
        发言

        Args:
            round_number: 回合数
            speech_order: 发言顺序
            total_speakers: 总发言人数
            prompt_text: 自定义提示文本（可选，用于复盘等场景）

        Returns:
            发言内容
        """
        if prompt_text:
            # 使用自定义提示（如复盘场景）
            self.console.print(Panel(
                f"[bold]发言顺序: {speech_order}/{total_speakers}[/bold]\n\n"
                f"{prompt_text}",
                title="💬 发言时间",
                border_style="cyan",
            ))
        else:
            # 默认的游戏内发言提示
            self.console.print(Panel(
                f"[bold]第 {round_number} 天 - 轮到你发言了[/bold]\n\n"
                f"发言顺序: {speech_order}/{total_speakers}\n\n"
                "请组织你的发言，可以：\n"
                "- 分析场上形势\n"
                "- 指认可疑玩家\n"
                "- 为自己辩护\n"
                "- 发起投票号召",
                title="🎤 发言时间",
                border_style="cyan",
            ))

        return await self.input_handler.get_speech_input(
            self._player.name if self._player else "你",
            max_length=500,
        )

    # ========== 投票 ==========

    async def vote(
        self,
        candidates: List[Player],
        vote_type: str = "exile",
    ) -> Optional[int]:
        """
        投票

        Args:
            candidates: 候选人列表
            vote_type: 投票类型 (exile/sheriff)

        Returns:
            投票给的玩家ID
        """
        if vote_type == "sheriff":
            title = "警长投票"
            prompt = "请投票选出警长:"
        else:
            title = "投票处决"
            prompt = "请投票选出要处决的玩家:"

        self.console.print(Panel(
            f"[bold]{title}[/bold]\n\n"
            "你拥有的票数: " + (f"[yellow]{self._player.vote_weight}票[/yellow]（警长）" if self._player and self._player.is_sheriff else "1票"),
            title="🗳️ 投票",
            border_style="yellow",
        ))

        return await self.input_handler.get_vote_input(
            self._player.name if self._player else "你",
            candidates,
            allow_abstain=True,
        )

    # ========== 警长竞选 ==========

    async def sheriff_election_decision(self) -> bool:
        """
        决定是否参与警长竞选

        Returns:
            是否参与
        """
        self.console.print(Panel(
            "[bold]警长竞选[/bold]\n\n"
            "警长拥有 1.5 票的投票权，\n"
            "是非常重要的领导位置。\n\n"
            "参与竞选需要发表竞选演说，\n"
            "向大家证明你值得信任。",
            title="👮 警长竞选",
            border_style="yellow",
        ))

        return await self.input_handler.confirm(
            "是否参与警长竞选?",
            default=True,
        )

    async def sheriff_speech(self) -> str:
        """
        警长竞选发言

        Returns:
            竞选发言内容
        """
        self.console.print(Panel(
            "[bold]请发表你的竞选演说[/bold]\n\n"
            "说服其他玩家投票给你！",
            title="👮 竞选演说",
            border_style="yellow",
        ))

        return await self.input_handler.get_speech_input(
            self._player.name if self._player else "你",
            max_length=300,
        )

    async def transfer_sheriff_badge(
        self,
        candidates: List[Player],
    ) -> Optional[int]:
        """
        移交警徽

        Args:
            candidates: 可以移交的玩家列表

        Returns:
            移交给的玩家ID
        """
        self.console.print(Panel(
            "[bold]你即将死去...[/bold]\n\n"
            "作为警长，你可以选择将警徽移交给一名玩家，\n"
            "或者选择撕毁警徽（不移交）。",
            title="👮 警徽移交",
            border_style="yellow",
        ))

        options = []
        for p in candidates:
            if p.is_alive and p.player_id != self._player.player_id:
                options.append(InputOption(
                    value=p.player_id,
                    label=f"{p.player_id}号",
                ))

        options.append(InputOption(
            value=None,
            label="撕毁警徽",
            shortcut="x",
            description="不移交给任何人",
        ))

        return await self.input_handler.get_choice(
            "选择警徽继承人:",
            options,
        )

    # ========== 遗言 ==========

    async def last_words(self) -> str:
        """
        遗言

        Returns:
            遗言内容
        """
        self.console.print(Panel(
            "[bold red]你死了...[/bold red]\n\n"
            "请留下你的遗言，\n"
            "也许能帮助同伴找出真凶。",
            title="💀 遗言",
            border_style="red",
        ))

        return await self.input_handler.get_speech_input(
            self._player.name if self._player else "你",
            max_length=300,
        )

    # ========== 查验结果显示 ==========

    def show_check_result(
        self,
        target_id: int,
        target_name: str,
        is_werewolf: bool,
    ) -> None:
        """
        显示预言家查验结果

        Args:
            target_id: 目标ID
            target_name: 目标名称
            is_werewolf: 是否是狼人
        """
        if is_werewolf:
            result_text = "[bold red]狼人[/bold red]"
            border_style = "red"
        else:
            result_text = "[bold green]好人[/bold green]"
            border_style = "green"

        self.console.print(Panel(
            f"[bold]查验结果[/bold]\n\n"
            f"{target_id}号 是 {result_text}",
            title="🔮 预言家查验",
            border_style=border_style,
        ))

    # ========== 私人信息显示 ==========

    def show_role_info(self) -> None:
        """显示角色信息"""
        if not self._player or not self._player.role:
            return

        role = self._player.role
        role_type = self._player.role_type

        # 根据角色类型显示不同信息
        extra_info = ""
        if role_type == RoleType.WEREWOLF:
            teammates = self.get_context("wolf_teammates", [])
            if teammates:
                extra_info = f"\n你的狼人同伴: {', '.join(str(t) + '号' for t in teammates)}"
        elif role_type == RoleType.WITCH:
            has_save = getattr(role, 'has_save_potion', True)
            has_poison = getattr(role, 'has_poison_potion', True)
            extra_info = f"\n解药: {'可用' if has_save else '已用'} | 毒药: {'可用' if has_poison else '已用'}"

        self.console.print(Panel(
            f"[bold]你的角色: {role_type.display_name}[/bold]\n"
            f"阵营: {role_type.faction.display_name}"
            f"{extra_info}",
            title="📋 角色信息",
            border_style=role_type.faction.color,
        ))


# 全局人类玩家控制器实例
_human_player: Optional[HumanPlayer] = None


def get_human_player() -> HumanPlayer:
    """获取全局人类玩家控制器"""
    global _human_player
    if _human_player is None:
        _human_player = HumanPlayer()
    return _human_player


def set_human_player(player: HumanPlayer) -> None:
    """设置全局人类玩家控制器"""
    global _human_player
    _human_player = player
