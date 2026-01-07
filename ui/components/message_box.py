"""
消息显示框组件
显示游戏消息、玩家发言、系统提示
"""
from __future__ import annotations
from typing import Optional, List, Dict, Any
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
import asyncio

from rich.console import Console
from rich.panel import Panel
from rich.text import Text
from rich.table import Table
from rich.live import Live
from rich.align import Align


class MessageType(Enum):
    """消息类型"""
    SYSTEM = "system"          # 系统消息
    SPEECH = "speech"          # 玩家发言
    ACTION = "action"          # 行动信息
    VOTE = "vote"              # 投票信息
    DEATH = "death"            # 死亡公告
    RESULT = "result"          # 结果公告
    PRIVATE = "private"        # 私人消息


@dataclass
class GameMessage:
    """游戏消息"""
    content: str
    msg_type: MessageType
    sender_id: Optional[int] = None
    sender_name: str = ""
    timestamp: datetime = field(default_factory=datetime.now)
    extra_data: Dict[str, Any] = field(default_factory=dict)

    @property
    def is_speech(self) -> bool:
        return self.msg_type == MessageType.SPEECH

    @property
    def is_system(self) -> bool:
        return self.msg_type == MessageType.SYSTEM


class MessageBox:
    """
    消息显示框组件

    功能：
    - 显示游戏消息
    - 支持逐字打印动画
    - 消息历史记录
    - 不同类型消息的样式
    """

    def __init__(
        self,
        console: Optional[Console] = None,
        max_history: int = 100,
    ):
        self.console = console or Console(force_terminal=True, width=120)
        self._messages: List[GameMessage] = []
        self._max_history = max_history
        self._typing_speed = 0.02  # 逐字打印速度

    @property
    def messages(self) -> List[GameMessage]:
        """获取消息历史"""
        return self._messages.copy()

    def clear(self) -> None:
        """清空消息"""
        self._messages.clear()

    def add_message(self, message: GameMessage) -> None:
        """添加消息"""
        self._messages.append(message)

        # 限制历史记录数量
        if len(self._messages) > self._max_history:
            self._messages = self._messages[-self._max_history:]

    # ========== 系统消息 ==========

    def system_message(
        self,
        content: str,
        important: bool = False,
    ) -> None:
        """
        显示系统消息

        Args:
            content: 消息内容
            important: 是否重要
        """
        msg = GameMessage(
            content=content,
            msg_type=MessageType.SYSTEM,
        )
        self.add_message(msg)

        if important:
            self.console.print(Panel(
                Text(content, style="bold yellow"),
                border_style="yellow",
                padding=(0, 1),
            ))
        else:
            self.console.print(f"[dim cyan]>>> {content}[/dim cyan]")

    def info(self, content: str) -> None:
        """显示信息"""
        self.console.print(f"[cyan]ℹ {content}[/cyan]")

    def success(self, content: str) -> None:
        """显示成功消息"""
        self.console.print(f"[green]✓ {content}[/green]")

    def warning(self, content: str) -> None:
        """显示警告"""
        self.console.print(f"[yellow]⚠ {content}[/yellow]")

    def error(self, content: str) -> None:
        """显示错误"""
        self.console.print(f"[red]✗ {content}[/red]")

    # ========== 玩家发言 ==========

    async def show_speech(
        self,
        player_id: int,
        player_name: str,
        content: str,
        is_human: bool = False,
        animated: bool = True,
    ) -> None:
        """
        显示玩家发言

        Args:
            player_id: 玩家ID
            player_name: 玩家名称
            content: 发言内容
            is_human: 是否是人类玩家
            animated: 是否使用动画
        """
        msg = GameMessage(
            content=content,
            msg_type=MessageType.SPEECH,
            sender_id=player_id,
            sender_name=player_name,
        )
        self.add_message(msg)

        # 选择样式
        if is_human:
            name_style = "bold green"
            border_style = "green"
        else:
            name_style = "bold cyan"
            border_style = "cyan"

        # 创建发言面板，标题包含玩家编号
        title = f"💬 {player_id}号"

        # 使用 Text 对象来正确处理多行文本
        text_content = Text(content)

        self.console.print(Panel(
            text_content,
            title=title,
            title_align="left",
            border_style=border_style,
            padding=(0, 1),
            expand=True,  # 确保面板扩展以适应内容
        ))
        self.console.print()  # 空行分隔

    async def _type_text(
        self,
        text: str,
        style: str = "white",
    ) -> None:
        """逐字打印文本"""
        # 直接显示完整面板，不再逐字打印以避免显示问题
        # 使用 Text 对象来正确处理多行文本
        text_content = Text(text)
        self.console.print(Panel(
            text_content,
            border_style="cyan",
            padding=(0, 1),
            expand=True,
        ))

    def show_speech_sync(
        self,
        player_id: int,
        player_name: str,
        content: str,
        is_human: bool = False,
    ) -> None:
        """同步显示玩家发言（不带动画）"""
        msg = GameMessage(
            content=content,
            msg_type=MessageType.SPEECH,
            sender_id=player_id,
            sender_name=player_name,
        )
        self.add_message(msg)

        if is_human:
            border_style = "green"
        else:
            border_style = "cyan"

        # 创建发言面板，标题包含玩家编号
        title = f"💬 {player_id}号"

        # 使用 Text 对象来正确处理多行文本
        text_content = Text(content)

        self.console.print(Panel(
            text_content,
            title=title,
            title_align="left",
            border_style=border_style,
            padding=(0, 1),
            expand=True,  # 确保面板扩展以适应内容
        ))
        self.console.print()

    # ========== 死亡公告 ==========

    def show_death_announce(
        self,
        deaths: List[Dict[str, Any]],
    ) -> None:
        """
        显示死亡公告

        Args:
            deaths: 死亡信息列表 [{player_id, player_name, death_reason}]
        """
        if not deaths:
            self.console.print(Panel(
                "[green]昨晚是平安夜，无人死亡[/green]",
                title="☀️ 天亮了",
                border_style="green",
            ))
            return

        content = Text()
        content.append("昨晚...\n\n", style="dim")

        for death in deaths:
            player_id = death.get("player_id")
            reason = death.get("death_reason", "死亡")

            content.append(f"  💀 {player_id}号 ", style="red")
            content.append(f"{reason}\n", style="dim red")

            msg = GameMessage(
                content=f"{player_id}号 {reason}",
                msg_type=MessageType.DEATH,
                sender_id=player_id,
                sender_name=f"{player_id}号",
            )
            self.add_message(msg)

        self.console.print(Panel(
            content,
            title="💀 死亡公告",
            border_style="red",
            padding=(1, 2),
        ))

    # ========== 投票信息 ==========

    def show_vote_action(
        self,
        voter_id: int,
        voter_name: str,
        target_id: Optional[int],
        target_name: str = "",
        vote_weight: float = 1.0,
    ) -> None:
        """
        显示投票行为

        Args:
            voter_id: 投票者ID
            voter_name: 投票者名称
            target_id: 目标ID
            target_name: 目标名称
            vote_weight: 票数权重
        """
        if target_id is None:
            vote_text = f"[dim]{voter_id}号 弃权[/dim]"
        else:
            weight_text = f"({vote_weight}票)" if vote_weight != 1.0 else ""
            vote_text = f"[cyan]{voter_id}号[/cyan] 投给 [yellow]{target_id}号[/yellow] {weight_text}"

        self.console.print(f"  🗳️ {vote_text}")

        msg = GameMessage(
            content=f"{voter_id}号 -> {target_id}号" if target_id else f"{voter_id}号 弃权",
            msg_type=MessageType.VOTE,
            sender_id=voter_id,
            sender_name=f"{voter_id}号",
        )
        self.add_message(msg)

    def show_vote_result(
        self,
        vote_counts: Dict[int, float],
        player_names: Dict[int, str],
        executed_id: Optional[int] = None,
    ) -> None:
        """
        显示投票结果

        Args:
            vote_counts: 票数统计 {player_id: votes}
            player_names: 玩家名称映射 {player_id: name}
            executed_id: 被处决的玩家ID
        """
        # 按票数排序
        sorted_votes = sorted(
            vote_counts.items(),
            key=lambda x: x[1],
            reverse=True,
        )

        table = Table(
            show_header=True,
            header_style="bold",
            box=None,
            padding=(0, 2),
        )

        table.add_column("玩家", justify="left")
        table.add_column("票数", justify="center")
        table.add_column("", justify="left")

        for player_id, votes in sorted_votes:
            if player_id == executed_id:
                style = "bold red"
                marker = "← 出局"
            else:
                style = ""
                marker = ""

            # 票数条
            bar_length = int(votes * 3)
            bar = "█" * bar_length

            table.add_row(
                f"[{style}]{player_id}号[/{style}]" if style else f"{player_id}号",
                f"[yellow]{votes}[/yellow]",
                f"[yellow]{bar}[/yellow] {marker}" if marker else f"[dim]{bar}[/dim]",
            )

        title = "投票结果"
        if executed_id:
            title = f"投票结果 - {executed_id}号 被处决"

        self.console.print(Panel(
            table,
            title=f"🗳️ {title}",
            border_style="yellow" if executed_id else "dim",
        ))

    # ========== 行动信息 ==========

    def show_action(
        self,
        action_text: str,
        style: str = "cyan",
    ) -> None:
        """
        显示行动信息

        Args:
            action_text: 行动文本
            style: 样式
        """
        self.console.print(f"[{style}]▶ {action_text}[/{style}]")

        msg = GameMessage(
            content=action_text,
            msg_type=MessageType.ACTION,
        )
        self.add_message(msg)

    def show_private_message(
        self,
        content: str,
        title: str = "私人消息",
    ) -> None:
        """
        显示私人消息（只有人类玩家能看到）

        Args:
            content: 消息内容
            title: 标题
        """
        self.console.print(Panel(
            Text(content, style="italic"),
            title=f"🔒 {title}",
            border_style="magenta",
            padding=(0, 1),
        ))

        msg = GameMessage(
            content=content,
            msg_type=MessageType.PRIVATE,
        )
        self.add_message(msg)

    # ========== 消息历史 ==========

    def show_message_history(
        self,
        last_n: int = 10,
        msg_types: List[MessageType] = None,
    ) -> None:
        """
        显示消息历史

        Args:
            last_n: 显示最后N条
            msg_types: 过滤消息类型
        """
        messages = self._messages

        if msg_types:
            messages = [m for m in messages if m.msg_type in msg_types]

        messages = messages[-last_n:]

        if not messages:
            self.console.print("[dim]没有消息记录[/dim]")
            return

        for msg in messages:
            time_str = msg.timestamp.strftime("%H:%M")
            type_icon = self._get_type_icon(msg.msg_type)

            if msg.sender_name:
                self.console.print(
                    f"[dim]{time_str}[/dim] {type_icon} [cyan]{msg.sender_name}[/cyan]: {msg.content}"
                )
            else:
                self.console.print(
                    f"[dim]{time_str}[/dim] {type_icon} {msg.content}"
                )

    def _get_type_icon(self, msg_type: MessageType) -> str:
        """获取消息类型图标"""
        icons = {
            MessageType.SYSTEM: "📢",
            MessageType.SPEECH: "💬",
            MessageType.ACTION: "▶",
            MessageType.VOTE: "🗳️",
            MessageType.DEATH: "💀",
            MessageType.RESULT: "📊",
            MessageType.PRIVATE: "🔒",
        }
        return icons.get(msg_type, "•")

    def render_divider(self, text: str = "") -> None:
        """渲染分隔线"""
        if text:
            self.console.print(f"[dim]{'─' * 20} {text} {'─' * 20}[/dim]")
        else:
            self.console.print(f"[dim]{'─' * 50}[/dim]")


def create_message_box(
    console: Optional[Console] = None,
    max_history: int = 100,
) -> MessageBox:
    """创建消息显示框组件"""
    return MessageBox(console, max_history)
