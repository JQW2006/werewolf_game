"""
观战模式
死亡后的上帝视角，显示所有玩家真实身份和夜晚行动
"""
from __future__ import annotations
from typing import TYPE_CHECKING, Optional, List, Dict, Any
from dataclasses import dataclass, field
from datetime import datetime

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich.layout import Layout
from rich.align import Align
from rich.live import Live
from rich.columns import Columns

if TYPE_CHECKING:
    from models.player import Player
    from models.enums import RoleType, ActionType


@dataclass
class NightAction:
    """夜晚行动记录"""
    round_number: int
    actor_id: int
    actor_name: str
    actor_role: str
    action_type: str
    target_id: Optional[int] = None
    target_name: str = ""
    result: str = ""
    timestamp: datetime = field(default_factory=datetime.now)


class SpectatorMode:
    """
    观战模式

    功能：
    - 显示所有玩家真实身份
    - 显示夜晚完整行动
    - 实时更新游戏状态
    - 上帝视角分析
    """

    def __init__(self, console: Optional[Console] = None):
        self.console = console or Console()
        self._enabled = False
        self._night_actions: List[NightAction] = []
        self._game_log: List[Dict[str, Any]] = []

    @property
    def is_enabled(self) -> bool:
        """是否启用观战模式"""
        return self._enabled

    def enable(self) -> None:
        """启用观战模式"""
        self._enabled = True
        self.console.print(Panel(
            "[bold yellow]你已死亡，进入观战模式[/bold yellow]\n\n"
            "现在你可以看到所有玩家的真实身份和夜晚行动。\n"
            "请保持安静，不要泄露任何信息。",
            title="👻 观战模式",
            border_style="yellow",
        ))

    def disable(self) -> None:
        """禁用观战模式"""
        self._enabled = False

    def add_night_action(self, action: NightAction) -> None:
        """添加夜晚行动记录"""
        self._night_actions.append(action)

    def add_game_log(self, log: Dict[str, Any]) -> None:
        """添加游戏日志"""
        self._game_log.append({
            **log,
            "timestamp": datetime.now(),
        })

    def clear_night_actions(self) -> None:
        """清空当晚行动"""
        self._night_actions.clear()

    # ========== 玩家信息显示 ==========

    def render_all_players(
        self,
        players: List[Player],
    ) -> None:
        """
        渲染所有玩家真实身份

        Args:
            players: 玩家列表
        """
        if not self._enabled:
            return

        table = Table(
            title="👁️ 上帝视角 - 玩家身份",
            show_header=True,
            header_style="bold",
            expand=True,
        )

        table.add_column("#", justify="center", width=4)
        table.add_column("玩家", justify="left")
        table.add_column("角色", justify="center", width=10)
        table.add_column("阵营", justify="center", width=10)
        table.add_column("状态", justify="center", width=8)
        table.add_column("特殊", justify="left")

        for player in sorted(players, key=lambda p: p.player_id):
            # 角色样式
            if player.role_type:
                if player.is_werewolf:
                    role_style = "bold red"
                    faction_style = "red"
                else:
                    role_style = "bold green"
                    faction_style = "green"
                role_name = player.role_type.display_name
                faction_name = player.faction.display_name if player.faction else "-"
            else:
                role_style = "dim"
                faction_style = "dim"
                role_name = "-"
                faction_name = "-"

            # 状态
            if player.is_alive:
                status = "[green]存活[/green]"
            else:
                status = f"[dim]死亡 R{player.death_round}[/dim]"

            # 特殊标记
            special = []
            if player.is_sheriff:
                special.append("👮警长")
            if player.is_human:
                special.append("👤人类")

            table.add_row(
                str(player.player_id),
                player.name,
                f"[{role_style}]{role_name}[/{role_style}]",
                f"[{faction_style}]{faction_name}[/{faction_style}]",
                status,
                " ".join(special),
            )

        self.console.print(table)

    def render_faction_summary(
        self,
        players: List[Player],
    ) -> None:
        """
        渲染阵营概览

        Args:
            players: 玩家列表
        """
        if not self._enabled:
            return

        # 统计各阵营
        wolves = [p for p in players if p.is_werewolf]
        villagers = [p for p in players if not p.is_werewolf]

        wolves_alive = [p for p in wolves if p.is_alive]
        villagers_alive = [p for p in villagers if p.is_alive]

        # 创建两列布局
        wolf_content = Text()
        wolf_content.append("🐺 狼人阵营\n\n", style="bold red")
        wolf_content.append(f"存活: {len(wolves_alive)}/{len(wolves)}\n\n", style="red")

        for p in wolves:
            if p.is_alive:
                wolf_content.append(f"  • {p.player_id}号 {p.name}\n", style="red")
            else:
                wolf_content.append(f"  • {p.player_id}号 {p.name} 💀\n", style="dim")

        villager_content = Text()
        villager_content.append("👥 好人阵营\n\n", style="bold green")
        villager_content.append(f"存活: {len(villagers_alive)}/{len(villagers)}\n\n", style="green")

        for p in villagers:
            role_name = p.role_type.display_name if p.role_type else "未知"
            if p.is_alive:
                villager_content.append(f"  • {p.player_id}号 {p.name} [{role_name}]\n", style="green")
            else:
                villager_content.append(f"  • {p.player_id}号 {p.name} [{role_name}] 💀\n", style="dim")

        self.console.print(Columns([
            Panel(wolf_content, border_style="red"),
            Panel(villager_content, border_style="green"),
        ]))

    # ========== 夜晚行动显示 ==========

    def render_night_actions(
        self,
        round_number: int,
    ) -> None:
        """
        渲染夜晚行动

        Args:
            round_number: 回合数
        """
        if not self._enabled:
            return

        actions = [a for a in self._night_actions if a.round_number == round_number]

        if not actions:
            self.console.print("[dim]本轮没有夜晚行动记录[/dim]")
            return

        table = Table(
            title=f"🌙 第 {round_number} 夜 - 行动记录",
            show_header=True,
            header_style="bold",
        )

        table.add_column("角色", justify="center", width=10)
        table.add_column("行动者", justify="left")
        table.add_column("行动", justify="center", width=8)
        table.add_column("目标", justify="left")
        table.add_column("结果", justify="left")

        # 按行动顺序排列
        action_order = ["guard", "wolf", "witch", "seer"]

        def get_order(a: NightAction) -> int:
            role_lower = a.actor_role.lower()
            for i, role in enumerate(action_order):
                if role in role_lower:
                    return i
            return len(action_order)

        sorted_actions = sorted(actions, key=get_order)

        for action in sorted_actions:
            # 确定样式
            if "狼人" in action.actor_role:
                style = "red"
            else:
                style = "cyan"

            target_text = f"{action.target_id}号 {action.target_name}" if action.target_id else "无"

            table.add_row(
                f"[{style}]{action.actor_role}[/{style}]",
                f"{action.actor_id}号 {action.actor_name}",
                action.action_type,
                target_text,
                action.result or "-",
            )

        self.console.print(table)

    def render_night_summary(
        self,
        round_number: int,
        wolf_target: Optional[Dict[str, Any]],
        witch_save: bool,
        witch_poison_target: Optional[Dict[str, Any]],
        guard_target: Optional[Dict[str, Any]],
        actual_deaths: List[Dict[str, Any]],
    ) -> None:
        """
        渲染夜晚总结

        Args:
            round_number: 回合数
            wolf_target: 狼人目标
            witch_save: 女巫是否救人
            witch_poison_target: 女巫毒杀目标
            guard_target: 守卫守护目标
            actual_deaths: 实际死亡
        """
        if not self._enabled:
            return

        content = Text()
        content.append(f"第 {round_number} 夜总结\n\n", style="bold")

        # 狼人行动
        if wolf_target:
            content.append(f"🐺 狼人杀: {wolf_target['player_id']}号 {wolf_target['name']}\n", style="red")
        else:
            content.append("🐺 狼人杀: 空刀\n", style="dim")

        # 守卫行动
        if guard_target:
            content.append(f"🛡️ 守卫守: {guard_target['player_id']}号 {guard_target['name']}\n", style="cyan")
        else:
            content.append("🛡️ 守卫守: 无\n", style="dim")

        # 女巫行动
        if witch_save:
            content.append("💊 女巫救: 是\n", style="green")
        else:
            content.append("💊 女巫救: 否\n", style="dim")

        if witch_poison_target:
            content.append(f"☠️ 女巫毒: {witch_poison_target['player_id']}号 {witch_poison_target['name']}\n", style="red")
        else:
            content.append("☠️ 女巫毒: 无\n", style="dim")

        # 实际结果
        content.append("\n实际结果:\n", style="bold")
        if actual_deaths:
            for death in actual_deaths:
                content.append(f"  💀 {death['player_id']}号 {death['name']} - {death.get('reason', '死亡')}\n", style="red")
        else:
            content.append("  ✨ 平安夜，无人死亡\n", style="green")

        self.console.print(Panel(
            content,
            title="👁️ 上帝视角 - 夜晚行动",
            border_style="yellow",
        ))

    # ========== 游戏分析 ==========

    def render_game_analysis(
        self,
        players: List[Player],
    ) -> None:
        """
        渲染游戏分析

        Args:
            players: 玩家列表
        """
        if not self._enabled:
            return

        wolves = [p for p in players if p.is_werewolf]
        villagers = [p for p in players if not p.is_werewolf]

        wolves_alive = sum(1 for p in wolves if p.is_alive)
        villagers_alive = sum(1 for p in villagers if p.is_alive)
        gods_alive = sum(1 for p in villagers if p.is_alive and p.role_type and p.role_type.is_special)

        content = Text()
        content.append("游戏形势分析\n\n", style="bold")

        # 人数对比
        content.append(f"狼人存活: [red]{wolves_alive}[/red]\n")
        content.append(f"好人存活: [green]{villagers_alive}[/green] (神职: {gods_alive})\n\n")

        # 胜率估计
        if wolves_alive == 0:
            content.append("预测: [green]好人即将获胜[/green]\n", style="bold")
        elif wolves_alive >= villagers_alive:
            content.append("预测: [red]狼人即将获胜[/red]\n", style="bold")
        elif wolves_alive >= gods_alive and gods_alive > 0:
            content.append("预测: [yellow]神职危险，形势紧张[/yellow]\n")
        else:
            remaining_nights = wolves_alive  # 简化估计
            content.append(f"预测: 还需约 {remaining_nights} 轮投票消灭狼人\n")

        self.console.print(Panel(
            content,
            title="📊 形势分析",
            border_style="cyan",
        ))

    def render_vote_prediction(
        self,
        players: List[Player],
        vote_history: List[Dict[str, Any]],
    ) -> None:
        """
        渲染投票预测

        Args:
            players: 玩家列表
            vote_history: 投票历史
        """
        if not self._enabled:
            return

        content = Text()
        content.append("投票分析\n\n", style="bold")

        # 分析狼人投票模式
        wolves = [p for p in players if p.is_werewolf and p.is_alive]
        wolf_ids = {p.player_id for p in wolves}

        if wolf_ids:
            content.append("存活狼人座位: ", style="red")
            content.append(", ".join(str(wid) for wid in sorted(wolf_ids)) + "\n\n", style="bold red")

        content.append("[dim]观察狼人是否统一投票，可以找到线索[/dim]")

        self.console.print(Panel(
            content,
            title="📊 投票分析",
            border_style="yellow",
        ))

    # ========== 观战提示 ==========

    def render_spectator_hint(
        self,
        hint_type: str,
        data: Dict[str, Any],
    ) -> None:
        """
        渲染观战提示

        Args:
            hint_type: 提示类型
            data: 提示数据
        """
        if not self._enabled:
            return

        hints = {
            "wolf_speech": "注意观察狼人 {names} 的发言逻辑",
            "seer_info": "预言家已知: {info}",
            "vote_pattern": "狼人票型: {pattern}",
            "key_moment": "关键时刻: {description}",
        }

        template = hints.get(hint_type, "{description}")
        message = template.format(**data)

        self.console.print(f"[dim]👁️ {message}[/dim]")

    def show_spectator_menu(self) -> None:
        """显示观战模式菜单"""
        self.console.print(Panel(
            "[bold]观战模式控制[/bold]\n\n"
            "[cyan][P][/cyan] 查看玩家身份\n"
            "[cyan][N][/cyan] 查看夜晚行动\n"
            "[cyan][A][/cyan] 查看形势分析\n"
            "[cyan][H][/cyan] 隐藏/显示身份\n"
            "[cyan][Q][/cyan] 退出观战",
            title="👻 观战菜单",
            border_style="yellow",
        ))


def create_spectator_mode(console: Optional[Console] = None) -> SpectatorMode:
    """创建观战模式实例"""
    return SpectatorMode(console)


# 全局观战模式实例
_spectator_mode: Optional[SpectatorMode] = None


def get_spectator_mode() -> SpectatorMode:
    """获取全局观战模式实例"""
    global _spectator_mode
    if _spectator_mode is None:
        _spectator_mode = SpectatorMode()
    return _spectator_mode


def set_spectator_mode(mode: SpectatorMode) -> None:
    """设置全局观战模式实例"""
    global _spectator_mode
    _spectator_mode = mode
