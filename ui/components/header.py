"""
游戏标题栏组件
显示游戏标题、当前阶段、回合信息
"""
from __future__ import annotations
from typing import TYPE_CHECKING, Optional
from datetime import datetime

from rich.console import Console, RenderableType
from rich.panel import Panel
from rich.text import Text
from rich.table import Table
from rich.align import Align
from rich.style import Style

if TYPE_CHECKING:
    from core.state_machine import GameStateMachine


# 血月狼人杀 ASCII 艺术标题
GAME_TITLE_ASCII = """
╔══════════════════════════════════════════════════════════════════╗
║   ██████╗ ██╗      ██████╗  ██████╗ ██████╗     ███╗   ███╗      ║
║   ██╔══██╗██║     ██╔═══██╗██╔═══██╗██╔══██╗    ████╗ ████║      ║
║   ██████╔╝██║     ██║   ██║██║   ██║██║  ██║    ██╔████╔██║      ║
║   ██╔══██╗██║     ██║   ██║██║   ██║██║  ██║    ██║╚██╔╝██║      ║
║   ██████╔╝███████╗╚██████╔╝╚██████╔╝██████╔╝    ██║ ╚═╝ ██║      ║
║   ╚═════╝ ╚══════╝ ╚═════╝  ╚═════╝ ╚═════╝     ╚═╝     ╚═╝      ║
║                                                                   ║
║   ██╗    ██╗███████╗██████╗ ███████╗██╗    ██╗ ██████╗ ██╗       ║
║   ██║    ██║██╔════╝██╔══██╗██╔════╝██║    ██║██╔═══██╗██║       ║
║   ██║ █╗ ██║█████╗  ██████╔╝█████╗  ██║ █╗ ██║██║   ██║██║       ║
║   ██║███╗██║██╔══╝  ██╔══██╗██╔══╝  ██║███╗██║██║   ██║██║       ║
║   ╚███╔███╔╝███████╗██║  ██║███████╗╚███╔███╔╝╚██████╔╝███████╗  ║
║    ╚══╝╚══╝ ╚══════╝╚═╝  ╚═╝╚══════╝ ╚══╝╚══╝  ╚═════╝ ╚══════╝  ║
╚══════════════════════════════════════════════════════════════════╝
"""

# 简化版标题
GAME_TITLE_SIMPLE = """
┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃           ◆ 血 月 狼 人 杀 ◆  Blood Moon Werewolf          ┃
┗━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┛
"""

# 狼人图案
WOLF_ART = """
    ⠀⠀⠀⠀⠀⠀⠀⠀⠀⣀⣤⣤⣤⣤⣀⠀⠀⠀⠀⠀⠀⠀⠀⠀
    ⠀⠀⠀⠀⠀⠀⢀⣴⣿⣿⣿⣿⣿⣿⣿⣿⣦⡀⠀⠀⠀⠀⠀⠀
    ⠀⠀⠀⠀⠀⣠⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣄⠀⠀⠀⠀⠀
    ⠀⠀⠀⠀⣼⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣧⠀⠀⠀⠀
    ⠀⠀⠀⢰⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⡆⠀⠀⠀
    ⠀⠀⠀⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⠀⠀⠀
    ⠀⠀⢸⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⡇⠀⠀
"""

# 月亮图案
MOON_ART = """
        ████████████████
      ██░░░░░░░░░░░░░░░░██
    ██░░░░░░░░░░░░░░░░░░░░██
   ██░░░░░░░░██████░░░░░░░░██
  ██░░░░░░░██░░░░░░██░░░░░░░██
  ██░░░░░░██░░░░░░░░██░░░░░░██
  ██░░░░░░██░░░░░░░░██░░░░░░██
   ██░░░░░░██████████░░░░░░██
    ██░░░░░░░░░░░░░░░░░░░░██
      ██░░░░░░░░░░░░░░░░██
        ████████████████
"""


class GameHeader:
    """
    游戏标题栏组件

    显示内容：
    - 游戏标题
    - 当前阶段
    - 回合数
    - 时间信息
    """

    def __init__(self, console: Optional[Console] = None):
        self.console = console or Console()
        self._use_ascii_art = True
        self._show_time = True

    def render_title(self, animated: bool = False) -> None:
        """
        渲染游戏标题

        Args:
            animated: 是否使用动画效果
        """
        if self._use_ascii_art:
            self.console.print(
                Text(GAME_TITLE_SIMPLE, style="bold red"),
                justify="center",
            )
        else:
            self.console.print(
                Panel(
                    Align.center(
                        Text("血月狼人杀", style="bold red on black")
                    ),
                    style="red",
                    padding=(1, 4),
                )
            )

    def render_status_bar(
        self,
        phase_name: str,
        round_number: int,
        is_night: bool = False,
        extra_info: str = "",
    ) -> None:
        """
        渲染状态栏

        Args:
            phase_name: 当前阶段名称
            round_number: 回合数
            is_night: 是否是夜晚
            extra_info: 额外信息
        """
        # 根据时间段选择颜色
        if is_night:
            time_icon = "🌙"
            bg_color = "grey23"
            border_color = "blue"
        else:
            time_icon = "☀️"
            bg_color = "grey27"
            border_color = "yellow"

        # 构建状态表格
        table = Table(
            show_header=False,
            show_edge=False,
            box=None,
            padding=(0, 2),
            expand=True,
        )

        table.add_column("left", justify="left", ratio=1)
        table.add_column("center", justify="center", ratio=2)
        table.add_column("right", justify="right", ratio=1)

        # 左侧：回合信息
        left_text = f"第 {round_number} 回合"

        # 中间：当前阶段
        center_text = f"{time_icon} {phase_name}"

        # 右侧：时间或额外信息
        if self._show_time:
            right_text = datetime.now().strftime("%H:%M")
        else:
            right_text = extra_info

        table.add_row(
            Text(left_text, style="cyan"),
            Text(center_text, style=f"bold {border_color}"),
            Text(right_text, style="dim"),
        )

        self.console.print(Panel(
            table,
            style=f"on {bg_color}",
            border_style=border_color,
            padding=(0, 1),
        ))

    def render_phase_banner(
        self,
        phase_name: str,
        description: str = "",
        style: str = "cyan",
    ) -> None:
        """
        渲染阶段横幅

        Args:
            phase_name: 阶段名称
            description: 阶段描述
            style: 样式
        """
        content = Text()
        content.append(f"═══ {phase_name} ═══", style=f"bold {style}")

        if description:
            content.append(f"\n{description}", style="dim")

        self.console.print(Panel(
            Align.center(content),
            border_style=style,
            padding=(0, 2),
        ))

    def render_night_banner(self, round_number: int) -> None:
        """渲染夜晚横幅"""
        content = f"""
[bold blue]{'═' * 20}[/bold blue]

    🌙 第 {round_number} 夜 降临 🌙

    天黑请闭眼...

[bold blue]{'═' * 20}[/bold blue]
"""
        self.console.print(Panel(
            Align.center(Text.from_markup(content)),
            border_style="blue",
            style="on grey15",
        ))

    def render_day_banner(self, round_number: int) -> None:
        """渲染白天横幅"""
        content = f"""
[bold yellow]{'═' * 20}[/bold yellow]

    ☀️ 第 {round_number} 天 天亮了 ☀️

    请睁眼...

[bold yellow]{'═' * 20}[/bold yellow]
"""
        self.console.print(Panel(
            Align.center(Text.from_markup(content)),
            border_style="yellow",
            style="on grey19",
        ))

    def render_game_over(
        self,
        winner: str,
        is_werewolf_win: bool,
    ) -> None:
        """
        渲染游戏结束画面

        Args:
            winner: 获胜阵营
            is_werewolf_win: 是否狼人获胜
        """
        if is_werewolf_win:
            style = "red"
            icon = "🐺"
            message = "狼人占领了村庄！"
        else:
            style = "green"
            icon = "🌟"
            message = "村民守护了和平！"

        content = f"""
[bold {style}]
╔══════════════════════════════════════╗
║                                      ║
║           GAME OVER                  ║
║                                      ║
║      {icon} {winner} {icon}
║                                      ║
║          {message}
║                                      ║
╚══════════════════════════════════════╝
[/bold {style}]
"""
        self.console.print(Panel(
            Align.center(Text.from_markup(content)),
            border_style=style,
        ))

    def render_welcome(self) -> None:
        """渲染欢迎界面"""
        self.console.clear()
        self.render_title()

        welcome_text = """
    欢迎来到血月狼人杀！

    在这个充满谎言与推理的游戏中，
    你将与 10 位 AI 玩家一同角逐。

    狼人隐藏在人群中，伺机而动...
    好人需要团结一致，找出狼人！

    你准备好了吗？
"""
        self.console.print(Panel(
            Text.from_markup(f"[dim]{welcome_text}[/dim]"),
            border_style="red",
        ))


def create_header(console: Optional[Console] = None) -> GameHeader:
    """创建游戏标题栏组件"""
    return GameHeader(console)
