"""
复盘引擎
用于回放和分析已完成的游戏
"""
from __future__ import annotations
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
import asyncio

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from core.game_record import GameRecord, GameEvent, RecordEventType
from models.enums import RoleType, Faction, DeathReason


@dataclass
class ReplayState:
    """复盘状态"""
    current_event_index: int = 0
    current_round: int = 0
    is_paused: bool = False
    playback_speed: float = 1.0


class ReplayEngine:
    """
    复盘引擎

    功能：
    - 逐事件回放游戏
    - 跳转到特定回合
    - 查看玩家行动轨迹
    - 分析关键决策
    """

    def __init__(self, console: Optional[Console] = None):
        self.console = console or Console()
        self.record: Optional[GameRecord] = None
        self.state = ReplayState()

    def load_record(self, record: GameRecord) -> None:
        """加载游戏记录"""
        self.record = record
        self.state = ReplayState()

    def load_from_file(self, filepath: str) -> bool:
        """从文件加载游戏记录"""
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                import json
                data = json.load(f)
                self.record = GameRecord.from_dict(data)
                self.state = ReplayState()
                return True
        except Exception as e:
            self.console.print(f"[red]加载失败: {e}[/red]")
            return False

    def show_game_info(self) -> None:
        """显示游戏基本信息"""
        if not self.record:
            self.console.print("[red]未加载游戏记录[/red]")
            return

        info = f"""
[bold]游戏ID:[/bold] {self.record.game_id}
[bold]开始时间:[/bold] {self.record.start_time.strftime('%Y-%m-%d %H:%M:%S') if self.record.start_time else '未知'}
[bold]结束时间:[/bold] {self.record.end_time.strftime('%Y-%m-%d %H:%M:%S') if self.record.end_time else '未知'}
[bold]胜利方:[/bold] {'狼人阵营' if self.record.winner == 'werewolf_win' else '好人阵营'}
[bold]总回合数:[/bold] {len(self.record.round_summaries)}
[bold]总事件数:[/bold] {len(self.record.events)}
"""
        self.console.print(Panel(info, title="游戏信息", border_style="cyan"))

    def show_players(self) -> None:
        """显示玩家列表"""
        if not self.record:
            return

        table = Table(title="玩家列表", show_header=True, header_style="bold")
        table.add_column("座位", justify="center", width=6)
        table.add_column("名称", justify="left", width=12)
        table.add_column("角色", justify="center", width=10)
        table.add_column("阵营", justify="center", width=10)
        table.add_column("类型", justify="center", width=8)

        for player_id, info in sorted(self.record.players.items(), key=lambda x: int(x[0])):
            role_type = info.get("role_type", "unknown")
            role_name = RoleType(role_type).display_name if role_type != "unknown" else "未知"

            faction = RoleType(role_type).faction if role_type != "unknown" else None
            faction_name = faction.display_name if faction else "未知"
            faction_color = faction.color if faction else "white"

            player_type = "人类" if info.get("player_type") == "human" else "AI"

            table.add_row(
                str(player_id),
                info.get("name", f"玩家{player_id}"),
                f"[{faction_color}]{role_name}[/{faction_color}]",
                f"[{faction_color}]{faction_name}[/{faction_color}]",
                player_type,
            )

        self.console.print(table)

    def show_round_summary(self, round_number: int) -> None:
        """显示某回合的总结"""
        if not self.record:
            return

        if round_number <= 0 or round_number > len(self.record.round_summaries):
            self.console.print(f"[red]无效的回合数: {round_number}[/red]")
            return

        summary = self.record.round_summaries[round_number - 1]

        content = f"[bold]第 {round_number} 回合总结[/bold]\n\n"

        # 夜晚死亡
        if summary.night_deaths:
            content += "[red]夜晚死亡:[/red]\n"
            for death in summary.night_deaths:
                player_id = death["player_id"]
                player_name = self.record.players.get(str(player_id), {}).get("name", f"玩家{player_id}")
                reason = DeathReason(death["reason"]).display_name
                content += f"  - {player_id}号 {player_name}: {reason}\n"
        else:
            content += "[green]平安夜[/green]\n"

        # 白天死亡
        if summary.day_deaths:
            content += "\n[yellow]白天死亡:[/yellow]\n"
            for death in summary.day_deaths:
                player_id = death["player_id"]
                player_name = self.record.players.get(str(player_id), {}).get("name", f"玩家{player_id}")
                reason = DeathReason(death["reason"]).display_name
                content += f"  - {player_id}号 {player_name}: {reason}\n"

        # 投票结果
        if summary.votes:
            content += "\n[cyan]投票记录:[/cyan]\n"
            vote_counts: Dict[int, int] = {}
            for voter_id, target_id in summary.votes.items():
                if target_id:
                    vote_counts[target_id] = vote_counts.get(target_id, 0) + 1

            for target_id, count in sorted(vote_counts.items(), key=lambda x: x[1], reverse=True):
                target_name = self.record.players.get(str(target_id), {}).get("name", f"玩家{target_id}")
                content += f"  - {target_id}号 {target_name}: {count}票\n"

        # 关键事件
        if summary.key_events:
            content += "\n[magenta]关键事件:[/magenta]\n"
            for event in summary.key_events:
                content += f"  - {event}\n"

        self.console.print(Panel(content, border_style="blue"))

    def show_player_timeline(self, player_id: int) -> None:
        """显示玩家的行动轨迹"""
        if not self.record:
            return

        events = self.record.get_events_by_player(player_id)
        player_info = self.record.players.get(str(player_id), {})
        player_name = player_info.get("name", f"玩家{player_id}")
        role_type = player_info.get("role_type", "unknown")
        role_name = RoleType(role_type).display_name if role_type != "unknown" else "未知"

        self.console.print(f"\n[bold]玩家 {player_id}号 {player_name} ({role_name}) 的行动轨迹[/bold]\n")

        for event in events:
            round_num = event.round_number
            phase = event.phase
            event_type = event.event_type.value

            # 格式化事件描述
            desc = self._format_event_description(event, player_id)
            if desc:
                self.console.print(f"  [dim]R{round_num} {phase}[/dim] - {desc}")

    def _format_event_description(self, event: GameEvent, focus_player_id: int) -> str:
        """格式化事件描述"""
        data = event.data
        event_type = event.event_type

        if event_type == RecordEventType.SPEECH:
            if data.get("speaker_id") == focus_player_id:
                content = data.get("content", "")[:50]
                return f"[cyan]发言:[/cyan] {content}..."

        elif event_type == RecordEventType.VOTE:
            if data.get("voter_id") == focus_player_id:
                target_id = data.get("target_id")
                if target_id:
                    return f"[yellow]投票给[/yellow] {target_id}号"
                else:
                    return "[dim]弃票[/dim]"

        elif event_type == RecordEventType.WOLF_KILL:
            if focus_player_id in data.get("wolves", []):
                target_id = data.get("target_id")
                return f"[red]参与击杀[/red] {target_id}号"
            elif data.get("target_id") == focus_player_id:
                return "[red]被狼人杀害[/red]"

        elif event_type == RecordEventType.SEER_CHECK:
            if data.get("seer_id") == focus_player_id:
                target_id = data.get("target_id")
                result = data.get("result")
                return f"[blue]查验[/blue] {target_id}号: {result}"
            elif data.get("target_id") == focus_player_id:
                result = data.get("result")
                return f"[blue]被预言家查验[/blue]: {result}"

        elif event_type == RecordEventType.WITCH_SAVE:
            if data.get("witch_id") == focus_player_id:
                if data.get("used"):
                    target_id = data.get("target_id")
                    return f"[green]使用解药救了[/green] {target_id}号"
            elif data.get("target_id") == focus_player_id and data.get("used"):
                return "[green]被女巫救了[/green]"

        elif event_type == RecordEventType.WITCH_POISON:
            if data.get("witch_id") == focus_player_id:
                if data.get("used"):
                    target_id = data.get("target_id")
                    return f"[red]使用毒药毒了[/red] {target_id}号"
            elif data.get("target_id") == focus_player_id and data.get("used"):
                return "[red]被女巫毒死[/red]"

        elif event_type == RecordEventType.GUARD_PROTECT:
            if data.get("guard_id") == focus_player_id:
                target_id = data.get("target_id")
                if target_id:
                    return f"[cyan]守护了[/cyan] {target_id}号"
            elif data.get("target_id") == focus_player_id:
                return "[cyan]被守卫守护[/cyan]"

        elif event_type == RecordEventType.HUNTER_SHOT:
            if data.get("hunter_id") == focus_player_id:
                target_id = data.get("target_id")
                if target_id:
                    return f"[yellow]开枪带走了[/yellow] {target_id}号"
            elif data.get("target_id") == focus_player_id:
                return "[yellow]被猎人带走[/yellow]"

        elif event_type == RecordEventType.PLAYER_DEATH:
            if data.get("player_id") == focus_player_id:
                reason = data.get("reason", "unknown")
                reason_name = DeathReason(reason).display_name if reason != "unknown" else "未知"
                return f"[red]死亡[/red]: {reason_name}"

        elif event_type == RecordEventType.SHERIFF_ELECTED:
            if data.get("sheriff_id") == focus_player_id:
                return "[gold1]当选警长[/gold1]"

        elif event_type == RecordEventType.SHERIFF_TRANSFER:
            if data.get("from_player") == focus_player_id:
                to_player = data.get("to_player")
                if to_player:
                    return f"[gold1]将警徽移交给[/gold1] {to_player}号"
                else:
                    return "[gold1]撕毁了警徽[/gold1]"
            elif data.get("to_player") == focus_player_id:
                return "[gold1]继承了警徽[/gold1]"

        return ""

    async def replay_round(self, round_number: int, speed: float = 1.0) -> None:
        """回放某一回合"""
        if not self.record:
            return

        events = self.record.get_events_by_round(round_number)

        self.console.print(f"\n[bold]回放第 {round_number} 回合[/bold]\n")

        for event in events:
            await self._display_event(event)
            await asyncio.sleep(0.5 / speed)

    async def _display_event(self, event: GameEvent) -> None:
        """显示单个事件"""
        event_type = event.event_type
        data = event.data

        # 根据事件类型格式化显示
        if event_type == RecordEventType.ROUND_START:
            self.console.print(f"\n[bold red]═══ 第 {event.round_number} 夜 ═══[/bold red]\n")

        elif event_type == RecordEventType.PHASE_CHANGE:
            to_phase = data.get("to_phase", "")
            if "DAY_START" in to_phase:
                self.console.print(f"\n[bold yellow]═══ 第 {event.round_number} 天 ═══[/bold yellow]\n")

        elif event_type == RecordEventType.DEATH_ANNOUNCE:
            deaths = data.get("deaths", [])
            if deaths:
                self.console.print("[red]昨晚死亡:[/red]")
                for death in deaths:
                    player_id = death["player_id"]
                    player_name = self.record.players.get(str(player_id), {}).get("name", f"玩家{player_id}")
                    self.console.print(f"  - {player_id}号 {player_name}")
            else:
                self.console.print("[green]昨晚是平安夜[/green]")

        elif event_type == RecordEventType.SPEECH:
            speaker_id = data.get("speaker_id")
            content = data.get("content", "")
            speaker_name = self.record.players.get(str(speaker_id), {}).get("name", f"玩家{speaker_id}")
            self.console.print(f"[cyan]{speaker_id}号 {speaker_name}:[/cyan] {content}")

        elif event_type == RecordEventType.VOTE:
            voter_id = data.get("voter_id")
            target_id = data.get("target_id")
            voter_name = self.record.players.get(str(voter_id), {}).get("name", f"玩家{voter_id}")
            if target_id:
                target_name = self.record.players.get(str(target_id), {}).get("name", f"玩家{target_id}")
                self.console.print(f"[yellow]{voter_id}号 {voter_name} → {target_id}号 {target_name}[/yellow]")
            else:
                self.console.print(f"[dim]{voter_id}号 {voter_name} 弃票[/dim]")

        elif event_type == RecordEventType.VOTE_RESULT:
            executed_id = data.get("executed_id")
            if executed_id:
                executed_name = self.record.players.get(str(executed_id), {}).get("name", f"玩家{executed_id}")
                self.console.print(f"[red]{executed_id}号 {executed_name} 被投票出局[/red]")
            else:
                self.console.print("[yellow]平票，无人出局[/yellow]")

        elif event_type == RecordEventType.GAME_END:
            winner = data.get("winner")
            winner_name = "狼人阵营" if winner == "werewolf_win" else "好人阵营"
            self.console.print(f"\n[bold]游戏结束！{winner_name}胜利！[/bold]\n")

    def show_statistics(self) -> None:
        """显示游戏统计"""
        if not self.record:
            return

        stats = self.record.generate_statistics()

        table = Table(title="游戏统计", show_header=True, header_style="bold")
        table.add_column("统计项", justify="left")
        table.add_column("数值", justify="right")

        table.add_row("总回合数", str(stats.get("total_rounds", 0)))
        table.add_row("总事件数", str(stats.get("total_events", 0)))

        if stats.get("duration"):
            minutes = int(stats["duration"] / 60)
            seconds = int(stats["duration"] % 60)
            table.add_row("游戏时长", f"{minutes}分{seconds}秒")

        death_summary = stats.get("death_summary", {})
        table.add_row("狼人击杀", str(death_summary.get("wolf_kills", 0)))
        table.add_row("投票出局", str(death_summary.get("votes", 0)))
        table.add_row("女巫毒杀", str(death_summary.get("witch_poison", 0)))
        table.add_row("猎人带走", str(death_summary.get("hunter_shot", 0)))

        self.console.print(table)

    async def interactive_replay(self) -> None:
        """交互式复盘"""
        if not self.record:
            self.console.print("[red]未加载游戏记录[/red]")
            return

        while True:
            self.console.print("\n[bold]复盘菜单[/bold]")
            self.console.print("1. 查看游戏信息")
            self.console.print("2. 查看玩家列表")
            self.console.print("3. 查看回合总结")
            self.console.print("4. 查看玩家轨迹")
            self.console.print("5. 回放回合")
            self.console.print("6. 查看统计")
            self.console.print("0. 退出")

            choice = input("\n请选择: ").strip()

            if choice == "1":
                self.show_game_info()
            elif choice == "2":
                self.show_players()
            elif choice == "3":
                round_num = input("输入回合数: ").strip()
                if round_num.isdigit():
                    self.show_round_summary(int(round_num))
            elif choice == "4":
                player_id = input("输入玩家ID: ").strip()
                if player_id.isdigit():
                    self.show_player_timeline(int(player_id))
            elif choice == "5":
                round_num = input("输入回合数: ").strip()
                if round_num.isdigit():
                    await self.replay_round(int(round_num))
            elif choice == "6":
                self.show_statistics()
            elif choice == "0":
                break
