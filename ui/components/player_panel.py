"""
玩家状态面板组件
显示所有玩家的状态信息
"""
from __future__ import annotations
from typing import TYPE_CHECKING, Optional, List, Dict

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich.columns import Columns
from rich.align import Align

if TYPE_CHECKING:
    from models.player import Player
    from models.enums import RoleType, Faction


class PlayerPanel:
    """
    玩家状态面板组件

    显示内容：
    - 玩家列表
    - 存活状态
    - 警长标记
    - 角色信息（观战模式）
    """

    def __init__(self, console: Optional[Console] = None):
        self.console = console or Console()
        self._show_roles = False  # 是否显示角色（观战模式）
        self._human_player_id: Optional[int] = None
        self._columns = 3  # 显示列数

    def set_spectator_mode(self, enabled: bool) -> None:
        """设置观战模式"""
        self._show_roles = enabled

    def set_human_player(self, player_id: int) -> None:
        """设置人类玩家ID"""
        self._human_player_id = player_id

    def render(
        self,
        players: List[Player],
        highlight_ids: List[int] = None,
        show_vote_count: Dict[int, float] = None,
    ) -> None:
        """
        渲染玩家面板

        Args:
            players: 玩家列表
            highlight_ids: 高亮的玩家ID
            show_vote_count: 投票计数 {player_id: votes}
        """
        highlight_ids = highlight_ids or []
        show_vote_count = show_vote_count or {}

        # 按座位号排序
        sorted_players = sorted(players, key=lambda p: p.player_id)

        # 创建玩家卡片
        cards = []
        for player in sorted_players:
            card = self._create_player_card(
                player,
                highlight=player.player_id in highlight_ids,
                vote_count=show_vote_count.get(player.player_id, 0),
            )
            cards.append(card)

        # 使用列布局显示
        self.console.print(Panel(
            Columns(cards, equal=True, expand=True),
            title="玩家",
            border_style="cyan",
        ))

    def render_compact(
        self,
        players: List[Player],
        show_status: bool = True,
    ) -> None:
        """
        渲染紧凑版玩家列表

        Args:
            players: 玩家列表
            show_status: 是否显示状态图标
        """
        table = Table(
            show_header=True,
            header_style="bold cyan",
            box=None,
            padding=(0, 1),
            expand=True,
        )

        table.add_column("#", justify="center", width=3)
        table.add_column("玩家", justify="left")
        table.add_column("状态", justify="center", width=8)

        if self._show_roles:
            table.add_column("角色", justify="center", width=8)
            table.add_column("阵营", justify="center", width=8)

        for player in sorted(players, key=lambda p: p.player_id):
            row = self._create_table_row(player, show_status)
            table.add_row(*row)

        self.console.print(Panel(
            table,
            title="玩家列表",
            border_style="cyan",
        ))

    def render_grid(
        self,
        players: List[Player],
        cols: int = 4,
    ) -> None:
        """
        渲染网格布局

        Args:
            players: 玩家列表
            cols: 列数
        """
        sorted_players = sorted(players, key=lambda p: p.player_id)

        table = Table(
            show_header=False,
            box=None,
            padding=(0, 1),
            expand=True,
        )

        for _ in range(cols):
            table.add_column(ratio=1)

        # 分行
        rows = []
        current_row = []
        for player in sorted_players:
            cell = self._create_grid_cell(player)
            current_row.append(cell)

            if len(current_row) >= cols:
                rows.append(current_row)
                current_row = []

        if current_row:
            while len(current_row) < cols:
                current_row.append("")
            rows.append(current_row)

        for row in rows:
            table.add_row(*row)

        self.console.print(Panel(
            table,
            title="座位图",
            border_style="cyan",
        ))

    def _create_player_card(
        self,
        player: Player,
        highlight: bool = False,
        vote_count: float = 0,
    ) -> Panel:
        """创建玩家卡片"""
        # 确定边框颜色
        if not player.is_alive:
            border_style = "dim"
        elif highlight:
            border_style = "yellow"
        elif player.player_id == self._human_player_id:
            border_style = "green"
        else:
            border_style = "white"

        # 构建内容
        content = Text()

        # 状态图标
        status_icons = []
        if player.is_sheriff:
            status_icons.append("👮")
        if player.player_id == self._human_player_id:
            status_icons.append("👤")
        if not player.is_alive:
            status_icons.append("💀")

        if status_icons:
            content.append(" ".join(status_icons) + "\n")

        # 角色信息（观战模式）
        if self._show_roles and player.role_type:
            role_style = "red" if player.is_werewolf else "green"
            content.append(f"{player.role_type.display_name}", style=role_style)

        # 投票数
        if vote_count > 0:
            content.append(f"\n票数: {vote_count}", style="yellow")

        return Panel(
            Align.center(content),
            title=f"{player.player_id}号",
            border_style=border_style,
            padding=(0, 1),
        )

    def _create_table_row(
        self,
        player: Player,
        show_status: bool,
    ) -> List[str]:
        """创建表格行"""
        row = []

        # 编号
        row.append(str(player.player_id))

        # 显示编号（简化显示）
        display_name = f"{player.player_id}号"
        if player.player_id == self._human_player_id:
            display_name += " [cyan](你)[/cyan]"
        if player.is_sheriff:
            display_name += " 👮"
        row.append(display_name)

        # 状态
        if show_status:
            if player.is_alive:
                row.append("[green]存活[/green]")
            else:
                death_icon = "💀"
                row.append(f"[dim]{death_icon} 死亡[/dim]")
        else:
            row.append("")

        # 角色（观战模式）
        if self._show_roles:
            if player.role_type:
                role_style = "red" if player.is_werewolf else "green"
                row.append(f"[{role_style}]{player.role_type.display_name}[/{role_style}]")
            else:
                row.append("-")

            # 阵营
            if player.faction:
                faction_style = "red" if player.is_werewolf else "green"
                row.append(f"[{faction_style}]{player.faction.display_name}[/{faction_style}]")
            else:
                row.append("-")

        return row

    def _create_grid_cell(self, player: Player) -> Text:
        """创建网格单元"""
        text = Text()

        # 编号
        text.append(f"[{player.player_id}] ", style="cyan")

        # 状态
        if player.is_alive:
            text.append(f"{player.player_id}号", style="white")
        else:
            text.append(f"{player.player_id}号", style="dim strikethrough")

        # 标记
        if player.is_sheriff:
            text.append(" 👮")
        if not player.is_alive:
            text.append(" 💀")

        return text

    def render_alive_count(self, players: List[Player]) -> None:
        """渲染存活人数统计"""
        alive_count = sum(1 for p in players if p.is_alive)
        dead_count = len(players) - alive_count

        werewolf_alive = sum(
            1 for p in players
            if p.is_alive and p.is_werewolf
        )
        villager_alive = alive_count - werewolf_alive

        table = Table(
            show_header=False,
            box=None,
            padding=(0, 2),
        )

        table.add_column()
        table.add_column(justify="right")

        table.add_row("存活人数", f"[green]{alive_count}[/green]")
        table.add_row("死亡人数", f"[red]{dead_count}[/red]")

        if self._show_roles:
            table.add_row("狼人存活", f"[red]{werewolf_alive}[/red]")
            table.add_row("好人存活", f"[green]{villager_alive}[/green]")

        self.console.print(Panel(
            table,
            title="人数统计",
            border_style="cyan",
            padding=(0, 1),
        ))

    def render_death_list(self, players: List[Player]) -> None:
        """渲染死亡玩家列表"""
        dead_players = [p for p in players if not p.is_alive]

        if not dead_players:
            return

        table = Table(
            show_header=True,
            header_style="bold",
            box=None,
            padding=(0, 1),
        )

        table.add_column("玩家", justify="left")
        table.add_column("死亡回合", justify="center")
        table.add_column("死因", justify="left")

        if self._show_roles:
            table.add_column("角色", justify="center")

        for player in sorted(dead_players, key=lambda p: p.death_round or 0):
            row = [
                f"{player.player_id}号",
                str(player.death_round) if player.death_round else "-",
                player.death_reason.display_name if player.death_reason else "-",
            ]

            if self._show_roles:
                if player.role_type:
                    role_style = "red" if player.is_werewolf else "green"
                    row.append(f"[{role_style}]{player.role_type.display_name}[/{role_style}]")
                else:
                    row.append("-")

            table.add_row(*row)

        self.console.print(Panel(
            table,
            title="💀 死亡名单",
            border_style="red",
        ))


def create_player_panel(console: Optional[Console] = None) -> PlayerPanel:
    """创建玩家面板组件"""
    return PlayerPanel(console)
