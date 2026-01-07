"""
操作菜单组件
显示可用操作和快捷键
"""
from __future__ import annotations
from typing import Optional, List, Callable, Any
from dataclasses import dataclass
from enum import Enum

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich.columns import Columns


class MenuStyle(Enum):
    """菜单样式"""
    HORIZONTAL = "horizontal"  # 水平排列
    VERTICAL = "vertical"      # 垂直排列
    GRID = "grid"              # 网格布局


@dataclass
class MenuItem:
    """菜单项"""
    key: str                   # 快捷键
    label: str                 # 显示文本
    description: str = ""      # 描述
    enabled: bool = True       # 是否可用
    action: Optional[Callable] = None  # 回调函数
    icon: str = ""             # 图标


class ActionMenu:
    """
    操作菜单组件

    功能：
    - 显示可用操作
    - 快捷键支持
    - 多种布局样式
    """

    def __init__(self, console: Optional[Console] = None):
        self.console = console or Console()
        self._items: List[MenuItem] = []
        self._style = MenuStyle.HORIZONTAL

    def set_style(self, style: MenuStyle) -> None:
        """设置菜单样式"""
        self._style = style

    def clear(self) -> None:
        """清空菜单"""
        self._items.clear()

    def add_item(self, item: MenuItem) -> None:
        """添加菜单项"""
        self._items.append(item)

    def add_items(self, items: List[MenuItem]) -> None:
        """批量添加菜单项"""
        self._items.extend(items)

    def render(self, title: str = "") -> None:
        """渲染菜单"""
        if not self._items:
            return

        if self._style == MenuStyle.HORIZONTAL:
            self._render_horizontal(title)
        elif self._style == MenuStyle.VERTICAL:
            self._render_vertical(title)
        else:
            self._render_grid(title)

    def _render_horizontal(self, title: str) -> None:
        """水平布局渲染"""
        items_text = []

        for item in self._items:
            if item.enabled:
                text = f"[cyan][{item.key}][/cyan] {item.icon}{item.label}"
            else:
                text = f"[dim][{item.key}] {item.icon}{item.label}[/dim]"
            items_text.append(text)

        menu_text = "  |  ".join(items_text)

        if title:
            self.console.print(Panel(
                menu_text,
                title=title,
                border_style="dim",
                padding=(0, 1),
            ))
        else:
            self.console.print(f"[dim]───[/dim] {menu_text} [dim]───[/dim]")

    def _render_vertical(self, title: str) -> None:
        """垂直布局渲染"""
        table = Table(
            show_header=False,
            box=None,
            padding=(0, 2),
        )

        table.add_column("key", width=4)
        table.add_column("label")
        table.add_column("desc")

        for item in self._items:
            if item.enabled:
                key_text = f"[cyan][{item.key}][/cyan]"
                label_text = f"{item.icon}{item.label}"
                desc_text = f"[dim]{item.description}[/dim]" if item.description else ""
            else:
                key_text = f"[dim][{item.key}][/dim]"
                label_text = f"[dim]{item.icon}{item.label}[/dim]"
                desc_text = f"[dim]{item.description}[/dim]" if item.description else ""

            table.add_row(key_text, label_text, desc_text)

        self.console.print(Panel(
            table,
            title=title or "操作菜单",
            border_style="cyan",
        ))

    def _render_grid(self, title: str, cols: int = 3) -> None:
        """网格布局渲染"""
        table = Table(
            show_header=False,
            box=None,
            padding=(0, 1),
            expand=True,
        )

        for _ in range(cols):
            table.add_column(ratio=1)

        rows = []
        current_row = []

        for item in self._items:
            if item.enabled:
                cell = f"[cyan][{item.key}][/cyan] {item.icon}{item.label}"
            else:
                cell = f"[dim][{item.key}] {item.icon}{item.label}[/dim]"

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
            title=title or "操作菜单",
            border_style="cyan",
        ))

    # ========== 预设菜单 ==========

    def render_main_menu(self) -> None:
        """渲染主菜单"""
        self._items = [
            MenuItem("1", "新游戏", "开始一局新游戏", icon="🎮 "),
            MenuItem("2", "继续游戏", "加载存档继续", icon="💾 "),
            MenuItem("3", "游戏复盘", "查看历史对局", icon="📊 "),
            MenuItem("4", "游戏设置", "调整游戏参数", icon="⚙️ "),
            MenuItem("q", "退出", "退出游戏", icon="🚪 "),
        ]
        self._style = MenuStyle.VERTICAL
        self.render("主菜单")

    def render_game_menu(self) -> None:
        """渲染游戏中菜单"""
        self._items = [
            MenuItem("h", "帮助", icon="❓ "),
            MenuItem("s", "保存", icon="💾 "),
            MenuItem("p", "暂停", icon="⏸️ "),
            MenuItem("q", "退出", icon="🚪 "),
        ]
        self._style = MenuStyle.HORIZONTAL
        self.render()

    def render_night_actions(
        self,
        role_type: str,
        available_actions: List[str],
    ) -> None:
        """渲染夜晚行动菜单"""
        action_items = {
            "wolf_kill": MenuItem("k", "杀人", "选择一名玩家击杀", icon="🐺 "),
            "seer_check": MenuItem("c", "查验", "查验一名玩家身份", icon="🔮 "),
            "witch_save": MenuItem("s", "救人", "使用解药救人", icon="💊 "),
            "witch_poison": MenuItem("p", "毒人", "使用毒药毒人", icon="☠️ "),
            "guard_protect": MenuItem("g", "守护", "守护一名玩家", icon="🛡️ "),
            "skip": MenuItem("0", "跳过", "不执行任何操作", icon="⏭️ "),
        }

        self._items = [
            action_items[action]
            for action in available_actions
            if action in action_items
        ]

        self._style = MenuStyle.VERTICAL
        self.render(f"🌙 {role_type} - 夜晚行动")

    def render_day_actions(self) -> None:
        """渲染白天行动菜单"""
        self._items = [
            MenuItem("s", "发言", "发表你的看法", icon="🎤 "),
            MenuItem("v", "投票", "投票处决玩家", icon="🗳️ "),
            MenuItem("i", "信息", "查看玩家信息", icon="ℹ️ "),
            MenuItem("h", "帮助", "游戏帮助", icon="❓ "),
        ]
        self._style = MenuStyle.HORIZONTAL
        self.render()

    def render_vote_options(
        self,
        candidates: List[Any],  # List[Player]
        allow_abstain: bool = True,
    ) -> None:
        """渲染投票选项"""
        self._items = []

        for player in candidates:
            sheriff_mark = "👮" if player.is_sheriff else ""
            self._items.append(MenuItem(
                str(player.player_id),
                f"{player.player_id}号 {sheriff_mark}",
                enabled=player.is_alive,
            ))

        if allow_abstain:
            self._items.append(MenuItem("0", "弃权", icon="⏭️ "))

        self._style = MenuStyle.GRID
        self.render("选择投票对象")

    def render_player_select(
        self,
        candidates: List[Any],  # List[Player]
        title: str = "选择玩家",
        allow_skip: bool = False,
    ) -> None:
        """渲染玩家选择菜单"""
        self._items = []

        for player in candidates:
            status = ""
            if not player.is_alive:
                status = "💀"
            elif player.is_sheriff:
                status = "👮"

            self._items.append(MenuItem(
                str(player.player_id),
                f"{player.player_id}号 {status}",
                enabled=player.is_alive,
            ))

        if allow_skip:
            self._items.append(MenuItem("0", "跳过", icon="⏭️ "))

        self._style = MenuStyle.GRID
        self.render(title)

    def render_confirmation(
        self,
        message: str,
        confirm_key: str = "y",
        cancel_key: str = "n",
    ) -> None:
        """渲染确认对话框"""
        self.console.print(f"\n[yellow]{message}[/yellow]")

        self._items = [
            MenuItem(confirm_key, "确认", icon="✓ "),
            MenuItem(cancel_key, "取消", icon="✗ "),
        ]
        self._style = MenuStyle.HORIZONTAL
        self.render()

    def render_role_select(
        self,
        roles: List[Any],  # List[RoleType]
    ) -> None:
        """渲染角色选择菜单"""
        role_icons = {
            "werewolf": "🐺",
            "seer": "🔮",
            "witch": "🧪",
            "guard": "🛡️",
            "hunter": "🔫",
            "villager": "👤",
        }

        self._items = []
        for i, role in enumerate(roles, 1):
            icon = role_icons.get(role.value, "")
            self._items.append(MenuItem(
                str(i),
                role.display_name,
                icon=f"{icon} ",
            ))

        self._items.append(MenuItem("r", "随机", "让系统随机分配", icon="🎲 "))

        self._style = MenuStyle.VERTICAL
        self.render("选择你的角色")

    def render_quick_tips(self, tips: List[str]) -> None:
        """渲染快速提示"""
        content = Text()
        for tip in tips:
            content.append(f"• {tip}\n", style="dim")

        self.console.print(Panel(
            content,
            title="💡 提示",
            border_style="dim",
            padding=(0, 1),
        ))


def create_action_menu(console: Optional[Console] = None) -> ActionMenu:
    """创建操作菜单组件"""
    return ActionMenu(console)
