"""
投票面板组件
显示投票过程和结果
"""
from __future__ import annotations
from typing import TYPE_CHECKING, Optional, List, Dict, Tuple
from dataclasses import dataclass
import asyncio

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich.progress import Progress, BarColumn, TextColumn
from rich.live import Live
from rich.align import Align
from rich.columns import Columns

if TYPE_CHECKING:
    from models.player import Player


@dataclass
class VoteRecord:
    """投票记录"""
    voter_id: int
    voter_name: str
    target_id: Optional[int]
    target_name: str
    weight: float = 1.0


class VotePanel:
    """
    投票面板组件

    功能：
    - 显示投票进度
    - 实时更新票数
    - 动画效果
    - 投票结果统计
    """

    def __init__(self, console: Optional[Console] = None):
        self.console = console or Console()
        self._votes: List[VoteRecord] = []
        self._candidates: List[Player] = []
        self._vote_counts: Dict[int, float] = {}

    def reset(self) -> None:
        """重置投票状态"""
        self._votes.clear()
        self._vote_counts.clear()

    def set_candidates(self, candidates: List[Player]) -> None:
        """设置候选人"""
        self._candidates = candidates
        self._vote_counts = {p.player_id: 0.0 for p in candidates}

    def add_vote(self, vote: VoteRecord) -> None:
        """添加投票"""
        self._votes.append(vote)

        if vote.target_id is not None:
            if vote.target_id not in self._vote_counts:
                self._vote_counts[vote.target_id] = 0.0
            self._vote_counts[vote.target_id] += vote.weight

    def render_voting_header(
        self,
        title: str = "投票环节",
        description: str = "",
    ) -> None:
        """渲染投票标题"""
        content = Text()
        content.append(f"🗳️ {title}\n", style="bold yellow")

        if description:
            content.append(description, style="dim")

        self.console.print(Panel(
            Align.center(content),
            border_style="yellow",
        ))

    def render_candidates(
        self,
        candidates: List[Player],
        current_votes: Dict[int, float] = None,
    ) -> None:
        """
        渲染候选人列表

        Args:
            candidates: 候选人列表
            current_votes: 当前票数
        """
        current_votes = current_votes or {}

        table = Table(
            show_header=True,
            header_style="bold",
            box=None,
            padding=(0, 2),
            expand=True,
        )

        table.add_column("#", justify="center", width=4)
        table.add_column("候选人", justify="left")
        table.add_column("当前票数", justify="center", width=10)
        table.add_column("票数条", justify="left", width=20)

        # 找出最高票数
        max_votes = max(current_votes.values()) if current_votes else 0

        for player in candidates:
            votes = current_votes.get(player.player_id, 0)

            # 票数条
            if max_votes > 0:
                bar_length = int((votes / max_votes) * 15)
            else:
                bar_length = 0

            bar = "█" * bar_length

            # 样式
            if votes > 0 and votes == max_votes:
                style = "yellow"
            else:
                style = "dim"

            table.add_row(
                str(player.player_id),
                f"{player.name}{'👮' if player.is_sheriff else ''}",
                f"[{style}]{votes}[/{style}]",
                f"[{style}]{bar}[/{style}]",
            )

        self.console.print(Panel(
            table,
            title="候选人",
            border_style="cyan",
        ))

    async def render_vote_animation(
        self,
        voter_name: str,
        target_name: str,
        weight: float = 1.0,
        delay: float = 0.5,
    ) -> None:
        """
        渲染投票动画

        Args:
            voter_name: 投票者名称
            target_name: 目标名称
            weight: 票数权重
            delay: 动画延迟
        """
        # 投票动画
        frames = ["🗳️ ", "🗳️ ▸", "🗳️ ▸▸", "🗳️ ▸▸▸"]

        for frame in frames:
            self.console.print(f"\r{frame}", end="")
            await asyncio.sleep(delay / len(frames))

        weight_text = f"({weight}票)" if weight != 1.0 else ""
        self.console.print(
            f"\r[cyan]{voter_name}[/cyan] 投给 [yellow]{target_name}[/yellow] {weight_text}"
        )

    def render_vote_sync(
        self,
        voter_name: str,
        target_name: str,
        weight: float = 1.0,
        abstain: bool = False,
    ) -> None:
        """同步渲染投票（无动画）"""
        if abstain:
            self.console.print(f"  🗳️ [dim]{voter_name} 弃权[/dim]")
        else:
            weight_text = f"({weight}票)" if weight != 1.0 else ""
            self.console.print(
                f"  🗳️ [cyan]{voter_name}[/cyan] → [yellow]{target_name}[/yellow] {weight_text}"
            )

    def render_live_results(
        self,
        candidates: List[Player],
        duration: float = 3.0,
    ) -> None:
        """
        实时渲染投票结果

        Args:
            candidates: 候选人列表
            duration: 显示时长
        """
        with Live(
            self._create_results_table(candidates),
            console=self.console,
            refresh_per_second=4,
        ) as live:
            # 这里可以添加动画效果
            live.update(self._create_results_table(candidates))

    def _create_results_table(
        self,
        candidates: List[Player],
    ) -> Panel:
        """创建结果表格"""
        table = Table(
            show_header=False,
            box=None,
            padding=(0, 1),
            expand=True,
        )

        table.add_column("name", ratio=1)
        table.add_column("bar", ratio=2)
        table.add_column("count", width=6)

        # 按票数排序
        sorted_candidates = sorted(
            candidates,
            key=lambda p: self._vote_counts.get(p.player_id, 0),
            reverse=True,
        )

        max_votes = max(self._vote_counts.values()) if self._vote_counts else 0

        for player in sorted_candidates:
            votes = self._vote_counts.get(player.player_id, 0)

            # 计算条形图长度
            if max_votes > 0:
                bar_length = int((votes / max_votes) * 20)
            else:
                bar_length = 0

            bar = "█" * bar_length + "░" * (20 - bar_length)

            # 高亮最高票
            if votes > 0 and votes == max_votes:
                style = "bold yellow"
            else:
                style = "dim"

            table.add_row(
                f"[{style}]{player.player_id}号 {player.name}[/{style}]",
                f"[{style}]{bar}[/{style}]",
                f"[{style}]{votes}[/{style}]",
            )

        return Panel(
            table,
            title="🗳️ 投票进度",
            border_style="yellow",
        )

    def render_final_result(
        self,
        candidates: List[Player],
        executed_id: Optional[int] = None,
        is_tie: bool = False,
    ) -> None:
        """
        渲染最终结果

        Args:
            candidates: 候选人列表
            executed_id: 被处决的玩家ID
            is_tie: 是否平票
        """
        table = Table(
            show_header=True,
            header_style="bold",
            box=None,
            padding=(0, 2),
        )

        table.add_column("排名", justify="center", width=6)
        table.add_column("玩家", justify="left")
        table.add_column("得票", justify="center", width=8)
        table.add_column("状态", justify="center", width=10)

        # 按票数排序
        sorted_candidates = sorted(
            candidates,
            key=lambda p: self._vote_counts.get(p.player_id, 0),
            reverse=True,
        )

        for rank, player in enumerate(sorted_candidates, 1):
            votes = self._vote_counts.get(player.player_id, 0)

            if player.player_id == executed_id:
                status = "[red]出局[/red]"
                style = "bold red"
            else:
                status = ""
                style = ""

            # 票数条
            max_votes = max(self._vote_counts.values()) if self._vote_counts else 0
            if max_votes > 0:
                bar_length = int((votes / max_votes) * 10)
            else:
                bar_length = 0
            bar = "█" * bar_length

            table.add_row(
                f"[{style}]{rank}[/{style}]" if style else str(rank),
                f"[{style}]{player.player_id}号 {player.name}[/{style}]" if style else f"{player.player_id}号 {player.name}",
                f"[yellow]{votes}[/yellow] {bar}",
                status,
            )

        # 确定标题
        if is_tie:
            title = "🗳️ 投票结果 - 平票"
            border_style = "yellow"
        elif executed_id:
            executed = next((p for p in candidates if p.player_id == executed_id), None)
            if executed:
                title = f"🗳️ 投票结果 - {executed.player_id}号 {executed.name} 被处决"
            else:
                title = "🗳️ 投票结果"
            border_style = "red"
        else:
            title = "🗳️ 投票结果"
            border_style = "cyan"

        self.console.print(Panel(
            table,
            title=title,
            border_style=border_style,
            padding=(1, 2),
        ))

    def render_vote_record(self) -> None:
        """渲染投票记录"""
        if not self._votes:
            return

        table = Table(
            show_header=True,
            header_style="bold dim",
            box=None,
            padding=(0, 1),
        )

        table.add_column("投票者", justify="left")
        table.add_column("→", justify="center", width=3)
        table.add_column("目标", justify="left")
        table.add_column("票数", justify="right", width=6)

        for vote in self._votes:
            if vote.target_id is None:
                target_text = "[dim]弃权[/dim]"
            else:
                target_text = f"{vote.target_id}号 {vote.target_name}"

            table.add_row(
                f"{vote.voter_id}号 {vote.voter_name}",
                "→",
                target_text,
                str(vote.weight) if vote.weight != 1.0 else "",
            )

        self.console.print(Panel(
            table,
            title="投票详情",
            border_style="dim",
        ))

    def get_vote_counts(self) -> Dict[int, float]:
        """获取票数统计"""
        return self._vote_counts.copy()

    def get_winner(self) -> Tuple[Optional[int], bool]:
        """
        获取获胜者

        Returns:
            (获胜者ID, 是否平票)
        """
        if not self._vote_counts:
            return None, False

        max_votes = max(self._vote_counts.values())
        if max_votes == 0:
            return None, False

        winners = [
            player_id for player_id, votes in self._vote_counts.items()
            if votes == max_votes
        ]

        if len(winners) > 1:
            return None, True  # 平票

        return winners[0], False


def create_vote_panel(console: Optional[Console] = None) -> VotePanel:
    """创建投票面板组件"""
    return VotePanel(console)
