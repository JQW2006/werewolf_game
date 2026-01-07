"""
终端UI主控制器
整合所有UI组件，提供统一的界面控制
"""
from __future__ import annotations
from typing import TYPE_CHECKING, Optional, List, Dict, Any
from dataclasses import dataclass
import asyncio
import os

from rich.console import Console
from rich.panel import Panel
from rich.layout import Layout
from rich.live import Live
from rich.text import Text
from rich.align import Align
from rich.table import Table

from config.settings import get_settings, UIConfig
from .components.header import GameHeader, create_header
from .components.player_panel import PlayerPanel, create_player_panel
from .components.message_box import MessageBox, create_message_box, MessageType
from .components.vote_panel import VotePanel, create_vote_panel, VoteRecord
from .components.action_menu import ActionMenu, create_action_menu, MenuItem, MenuStyle

if TYPE_CHECKING:
    from models.player import Player
    from core.state_machine import GameStateMachine
    from models.enums import GamePhase


class TerminalUI:
    """
    终端UI主控制器

    功能：
    - 整合所有UI组件
    - 提供统一的界面刷新
    - 管理布局和主题
    - 处理动画效果
    """

    def __init__(
        self,
        config: Optional[UIConfig] = None,
    ):
        self.config = config or get_settings().ui
        self.console = Console(
            force_terminal=True,
            color_system="truecolor",
            width=120,  # 设置固定宽度以避免显示问题
        )

        # 初始化组件
        self.header = create_header(self.console)
        self.player_panel = create_player_panel(self.console)
        self.message_box = create_message_box(self.console)
        self.vote_panel = create_vote_panel(self.console)
        self.action_menu = create_action_menu(self.console)

        # 状态
        self._players: List[Player] = []
        self._human_player_id: Optional[int] = None
        self._current_phase: Optional[str] = None
        self._round_number: int = 0
        self._is_spectator_mode: bool = False

    # ========== 初始化 ==========

    def set_players(self, players: List[Player]) -> None:
        """设置玩家列表"""
        self._players = players

    def set_human_player(self, player_id: int) -> None:
        """设置人类玩家ID"""
        self._human_player_id = player_id
        self.player_panel.set_human_player(player_id)

    def set_spectator_mode(self, enabled: bool) -> None:
        """设置观战模式"""
        self._is_spectator_mode = enabled
        self.player_panel.set_spectator_mode(enabled)

    # ========== 屏幕控制 ==========

    def clear_screen(self) -> None:
        """清屏"""
        self.console.clear()

    def refresh(self) -> None:
        """刷新界面"""
        pass  # 在 Live 模式下自动刷新

    # ========== 欢迎界面 ==========

    def show_welcome(self) -> None:
        """显示欢迎界面"""
        self.clear_screen()
        self.header.render_welcome()

    def show_main_menu(self) -> None:
        """显示主菜单"""
        self.action_menu.render_main_menu()

    # ========== 游戏阶段显示 ==========

    def show_phase_header(
        self,
        phase_name: str,
        round_number: int,
        is_night: bool = False,
    ) -> None:
        """显示阶段标题"""
        self._current_phase = phase_name
        self._round_number = round_number

        self.header.render_status_bar(
            phase_name=phase_name,
            round_number=round_number,
            is_night=is_night,
        )

    def show_night_start(self, round_number: int) -> None:
        """显示夜晚开始"""
        self.clear_screen()
        self.header.render_night_banner(round_number)

    def show_day_start(self, round_number: int) -> None:
        """显示白天开始"""
        self.clear_screen()
        self.header.render_day_banner(round_number)

    def show_phase_banner(
        self,
        title: str,
        description: str = "",
        style: str = "cyan",
    ) -> None:
        """显示阶段横幅"""
        self.header.render_phase_banner(title, description, style)

    # ========== 玩家面板 ==========

    def show_players(
        self,
        highlight_ids: List[int] = None,
        show_votes: Dict[int, float] = None,
    ) -> None:
        """显示玩家列表"""
        self.player_panel.render(
            self._players,
            highlight_ids=highlight_ids,
            show_vote_count=show_votes,
        )

    def show_players_compact(self) -> None:
        """显示紧凑版玩家列表"""
        self.player_panel.render_compact(self._players)

    def show_players_grid(self) -> None:
        """显示网格布局玩家列表"""
        self.player_panel.render_grid(self._players)

    def show_alive_count(self) -> None:
        """显示存活人数"""
        self.player_panel.render_alive_count(self._players)

    def show_death_list(self) -> None:
        """显示死亡名单"""
        self.player_panel.render_death_list(self._players)

    # ========== 消息显示 ==========

    def system_message(
        self,
        message: str,
        important: bool = False,
    ) -> None:
        """显示系统消息"""
        self.message_box.system_message(message, important)

    def info(self, message: str) -> None:
        """显示信息"""
        self.message_box.info(message)

    def success(self, message: str) -> None:
        """显示成功消息"""
        self.message_box.success(message)

    def warning(self, message: str) -> None:
        """显示警告"""
        self.message_box.warning(message)

    def error(self, message: str) -> None:
        """显示错误"""
        self.message_box.error(message)

    async def show_speech(
        self,
        player_id: int,
        player_name: str,
        content: str,
        animated: bool = True,
    ) -> None:
        """显示玩家发言"""
        is_human = player_id == self._human_player_id
        await self.message_box.show_speech(
            player_id,
            player_name,
            content,
            is_human=is_human,
            animated=animated and self.config.enable_animations,
        )

    def show_speech_sync(
        self,
        player_id: int,
        player_name: str,
        content: str,
    ) -> None:
        """同步显示玩家发言"""
        is_human = player_id == self._human_player_id
        self.message_box.show_speech_sync(
            player_id,
            player_name,
            content,
            is_human=is_human,
        )

    def show_death_announce(
        self,
        deaths: List[Dict[str, Any]],
    ) -> None:
        """显示死亡公告"""
        self.message_box.show_death_announce(deaths)

    def show_private_message(
        self,
        content: str,
        title: str = "私人消息",
    ) -> None:
        """显示私人消息"""
        self.message_box.show_private_message(content, title)

    def show_divider(self, text: str = "") -> None:
        """显示分隔线"""
        self.message_box.render_divider(text)

    async def show_review_speech(
        self,
        player_id: int,
        player_name: str,
        role_name: str,
        status: str,
        content: str,
    ) -> None:
        """
        显示复盘发言

        Args:
            player_id: 玩家ID
            player_name: 玩家名称
            role_name: 角色名称
            status: 玩家状态（存活/已出局）
            content: 发言内容
        """
        # 根据角色设置颜色
        role_colors = {
            "狼人": "red",
            "预言家": "blue",
            "女巫": "magenta",
            "守卫": "green",
            "猎人": "yellow",
            "村民": "white",
        }
        role_color = role_colors.get(role_name, "white")
        status_color = "green" if status == "存活" else "dim"

        # 显示带角色标签的发言
        self.console.print()
        self.console.print(
            f"[bold]{player_id}号 {player_name}[/bold] "
            f"[{role_color}][{role_name}][/{role_color}] "
            f"[{status_color}]({status})[/{status_color}]"
        )
        self.console.print(f"  [italic]{content}[/italic]")
        await asyncio.sleep(0.3)  # 短暂延迟以便阅读

    # ========== 投票显示 ==========

    def show_vote_header(
        self,
        title: str = "投票环节",
        description: str = "",
    ) -> None:
        """显示投票标题"""
        self.vote_panel.render_voting_header(title, description)

    def show_candidates(
        self,
        candidates: List[Player],
        current_votes: Dict[int, float] = None,
    ) -> None:
        """显示候选人"""
        self.vote_panel.set_candidates(candidates)
        self.vote_panel.render_candidates(candidates, current_votes)

    def show_vote(
        self,
        voter_id: int,
        voter_name: str,
        target_id: Optional[int],
        target_name: str,
        weight: float = 1.0,
    ) -> None:
        """显示投票"""
        self.vote_panel.add_vote(VoteRecord(
            voter_id=voter_id,
            voter_name=voter_name,
            target_id=target_id,
            target_name=target_name,
            weight=weight,
        ))
        self.vote_panel.render_vote_sync(
            voter_name,
            target_name,
            weight,
            abstain=(target_id is None),
        )

    def update_vote_display(self, candidates: List[Player]) -> None:
        """更新投票显示（实时显示票数）"""
        self.vote_panel.render_candidates(candidates, self.vote_panel.get_vote_counts())

    def show_vote_result(
        self,
        candidates: List[Player],
        executed_id: Optional[int] = None,
        is_tie: bool = False,
    ) -> None:
        """显示投票结果"""
        self.vote_panel.render_final_result(
            candidates,
            executed_id=executed_id,
            is_tie=is_tie,
        )

    def reset_vote_panel(self) -> None:
        """重置投票面板"""
        self.vote_panel.reset()

    # ========== 操作菜单 ==========

    def show_game_menu(self) -> None:
        """显示游戏菜单"""
        self.action_menu.render_game_menu()

    def show_night_actions(
        self,
        role_type: str,
        available_actions: List[str],
    ) -> None:
        """显示夜晚行动菜单"""
        self.action_menu.render_night_actions(role_type, available_actions)

    def show_day_actions(self) -> None:
        """显示白天行动菜单"""
        self.action_menu.render_day_actions()

    def show_player_select(
        self,
        candidates: List[Player],
        title: str = "选择玩家",
        allow_skip: bool = False,
    ) -> None:
        """显示玩家选择菜单"""
        self.action_menu.render_player_select(candidates, title, allow_skip)

    def show_role_select(self, roles: List[Any]) -> None:
        """显示角色选择菜单"""
        self.action_menu.render_role_select(roles)

    def show_tips(self, tips: List[str]) -> None:
        """显示提示"""
        self.action_menu.render_quick_tips(tips)

    # ========== 特殊界面 ==========

    def show_role_reveal(
        self,
        role_type: str,
        role_name: str,
        faction: str,
        faction_color: str,
        extra_info: str = "",
    ) -> None:
        """显示角色揭示"""
        content = f"""
[bold]你的身份是...[/bold]

    [{faction_color}]╔════════════════════════════════╗[/{faction_color}]
    [{faction_color}]║                                ║[/{faction_color}]
    [{faction_color}]║   [bold]{role_name:^26}[/bold]   ║[/{faction_color}]
    [{faction_color}]║                                ║[/{faction_color}]
    [{faction_color}]║        {faction:^20}        ║[/{faction_color}]
    [{faction_color}]║                                ║[/{faction_color}]
    [{faction_color}]╚════════════════════════════════╝[/{faction_color}]
"""

        if extra_info:
            content += f"\n{extra_info}"

        self.console.print(Panel(
            Text.from_markup(content),
            border_style=faction_color,
        ))

    def show_game_over(
        self,
        winner: str,
        is_werewolf_win: bool,
    ) -> None:
        """显示游戏结束"""
        self.clear_screen()
        self.header.render_game_over(winner, is_werewolf_win)

    def show_game_summary(
        self,
        stats: Dict[str, Any],
    ) -> None:
        """显示游戏总结"""
        table = Table(
            show_header=True,
            header_style="bold",
            title="游戏统计",
        )

        table.add_column("项目", justify="left")
        table.add_column("数值", justify="right")

        for key, value in stats.items():
            table.add_row(key, str(value))

        self.console.print(Panel(table, border_style="cyan"))

    # ========== 确认查验结果 ==========

    def show_seer_result(
        self,
        target_id: int,
        target_name: str,
        is_werewolf: bool,
    ) -> None:
        """显示预言家查验结果"""
        if is_werewolf:
            result = "[bold red]狼人[/bold red]"
            style = "red"
            icon = "🐺"
        else:
            result = "[bold green]好人[/bold green]"
            style = "green"
            icon = "👤"

        content = f"""
[bold]查验结果[/bold]

    {target_id}号 是 {result} {icon}
"""

        self.console.print(Panel(
            Text.from_markup(content),
            title="🔮 预言家查验",
            border_style=style,
        ))

    def show_witch_info(
        self,
        killed_id: Optional[int],
        killed_name: str,
        has_save: bool,
        has_poison: bool,
    ) -> None:
        """显示女巫信息"""
        potion_status = []
        if has_save:
            potion_status.append("[green]解药: 可用[/green]")
        else:
            potion_status.append("[dim]解药: 已用[/dim]")
        if has_poison:
            potion_status.append("[red]毒药: 可用[/red]")
        else:
            potion_status.append("[dim]毒药: 已用[/dim]")

        content = f"""
[bold]女巫信息[/bold]

药水状态: {' | '.join(potion_status)}
"""

        if killed_id:
            content += f"\n今晚 [red]{killed_id}号[/red] 被狼人杀害了！"
        else:
            content += "\n今晚没有人被狼人杀害。"

        self.console.print(Panel(
            Text.from_markup(content),
            title="🧪 女巫行动",
            border_style="magenta",
        ))

    def show_guard_info(
        self,
        last_protected_id: Optional[int],
        last_protected_name: str,
    ) -> None:
        """显示守卫信息"""
        content = "[bold]守卫信息[/bold]\n\n"

        if last_protected_id:
            content += f"昨晚守护了 [cyan]{last_protected_id}号[/cyan]，今晚不能再守同一人。"
        else:
            content += "今晚可以守护任何人。"

        self.console.print(Panel(
            Text.from_markup(content),
            title="🛡️ 守卫行动",
            border_style="cyan",
        ))

    def show_wolf_info(
        self,
        teammates: List[Dict[str, Any]],
    ) -> None:
        """显示狼人信息"""
        content = "[bold]狼人信息[/bold]\n\n你的同伴:\n"

        for tm in teammates:
            content += f"  • {tm['player_id']}号 [red]狼人[/red]\n"

        self.console.print(Panel(
            Text.from_markup(content),
            title="🐺 狼人行动",
            border_style="red",
        ))

    def show_wolf_suggestion(
        self,
        wolf_id: int,
        wolf_name: str,
        target_id: Optional[int],
        target_name: str,
        reason: str,
    ) -> None:
        """显示狼人队友的击杀建议"""
        if target_id:
            suggestion_text = f"建议击杀 [bold red]{target_id}号 {target_name}[/bold red]"
        else:
            suggestion_text = "[dim]暂无建议[/dim]"

        content = f"""
[bold]{wolf_id}号 {wolf_name}[/bold] 的建议:

  {suggestion_text}

  [dim]理由: {reason}[/dim]
"""

        self.console.print(Panel(
            Text.from_markup(content),
            title="🐺 狼人讨论",
            border_style="dark_red",
        ))

    # ========== 辅助方法 ==========

    async def wait_for_key(self, message: str = "按回车键继续...") -> None:
        """等待按键"""
        self.console.print(f"\n[dim]{message}[/dim]")
        await asyncio.get_event_loop().run_in_executor(
            None,
            input,
        )

    def wait_for_key_sync(self, message: str = "按回车键继续...") -> None:
        """同步等待按键"""
        self.console.print(f"\n[dim]{message}[/dim]")
        input()

    async def countdown(
        self,
        seconds: int,
        message: str = "倒计时",
    ) -> None:
        """倒计时"""
        for i in range(seconds, 0, -1):
            self.console.print(f"\r[yellow]{message}: {i}[/yellow]", end="")
            await asyncio.sleep(1)
        self.console.print(f"\r[green]{message}: 完成[/green]   ")

    def print(self, *args, **kwargs) -> None:
        """打印"""
        self.console.print(*args, **kwargs)

    def print_centered(self, text: str, style: str = "") -> None:
        """居中打印"""
        self.console.print(Align.center(Text(text, style=style)))


# ========== 工厂函数 ==========

_terminal_ui: Optional[TerminalUI] = None


def get_terminal_ui() -> TerminalUI:
    """获取全局终端UI实例"""
    global _terminal_ui
    if _terminal_ui is None:
        _terminal_ui = TerminalUI()
    return _terminal_ui


def set_terminal_ui(ui: TerminalUI) -> None:
    """设置全局终端UI实例"""
    global _terminal_ui
    _terminal_ui = ui


def create_terminal_ui(config: Optional[UIConfig] = None) -> TerminalUI:
    """创建终端UI实例"""
    return TerminalUI(config)
