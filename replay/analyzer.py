"""
游戏分析器
分析游戏中的关键决策和转折点
"""
from __future__ import annotations
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from core.game_record import GameRecord, GameEvent, RecordEventType
from models.enums import RoleType, Faction


@dataclass
class KeyMoment:
    """关键时刻"""
    round_number: int
    phase: str
    description: str
    impact: str  # 影响描述
    players_involved: List[int] = field(default_factory=list)
    importance: int = 5  # 1-10


@dataclass
class PlayerAnalysis:
    """玩家分析"""
    player_id: int
    name: str
    role: str
    faction: str

    # 行为统计
    speech_count: int = 0
    vote_count: int = 0
    correct_votes: int = 0  # 投票给敌对阵营的次数
    wrong_votes: int = 0  # 投票给己方阵营的次数

    # 特殊行动
    abilities_used: List[str] = field(default_factory=list)

    # 评估
    performance_score: float = 0.0
    notes: List[str] = field(default_factory=list)


class GameAnalyzer:
    """
    游戏分析器

    功能：
    - 识别关键转折点
    - 分析玩家表现
    - 评估决策质量
    - 生成游戏报告
    """

    def __init__(self, console: Optional[Console] = None):
        self.console = console or Console()
        self.record: Optional[GameRecord] = None
        self.key_moments: List[KeyMoment] = []
        self.player_analyses: Dict[int, PlayerAnalysis] = {}

    def load_record(self, record: GameRecord) -> None:
        """加载游戏记录"""
        self.record = record
        self.key_moments = []
        self.player_analyses = {}

    def analyze(self) -> None:
        """执行完整分析"""
        if not self.record:
            return

        self._analyze_players()
        self._find_key_moments()
        self._evaluate_performances()

    def _analyze_players(self) -> None:
        """分析所有玩家"""
        if not self.record:
            return

        for player_id_str, info in self.record.players.items():
            player_id = int(player_id_str)
            role_type = info.get("role_type", "unknown")

            analysis = PlayerAnalysis(
                player_id=player_id,
                name=info.get("name", f"玩家{player_id}"),
                role=RoleType(role_type).display_name if role_type != "unknown" else "未知",
                faction=RoleType(role_type).faction.value if role_type != "unknown" else "unknown",
            )

            # 统计发言和投票
            events = self.record.get_events_by_player(player_id)
            for event in events:
                if event.event_type == RecordEventType.SPEECH:
                    if event.data.get("speaker_id") == player_id:
                        analysis.speech_count += 1

                elif event.event_type == RecordEventType.VOTE:
                    if event.data.get("voter_id") == player_id:
                        analysis.vote_count += 1
                        target_id = event.data.get("target_id")
                        if target_id:
                            self._evaluate_vote(analysis, target_id)

                # 记录技能使用
                elif event.event_type == RecordEventType.SEER_CHECK:
                    if event.data.get("seer_id") == player_id:
                        target_id = event.data.get("target_id")
                        result = event.data.get("result")
                        analysis.abilities_used.append(f"查验{target_id}号({result})")

                elif event.event_type == RecordEventType.WITCH_SAVE:
                    if event.data.get("witch_id") == player_id and event.data.get("used"):
                        target_id = event.data.get("target_id")
                        analysis.abilities_used.append(f"救了{target_id}号")

                elif event.event_type == RecordEventType.WITCH_POISON:
                    if event.data.get("witch_id") == player_id and event.data.get("used"):
                        target_id = event.data.get("target_id")
                        analysis.abilities_used.append(f"毒了{target_id}号")

                elif event.event_type == RecordEventType.GUARD_PROTECT:
                    if event.data.get("guard_id") == player_id:
                        target_id = event.data.get("target_id")
                        if target_id:
                            analysis.abilities_used.append(f"守护{target_id}号")

                elif event.event_type == RecordEventType.HUNTER_SHOT:
                    if event.data.get("hunter_id") == player_id:
                        target_id = event.data.get("target_id")
                        if target_id:
                            analysis.abilities_used.append(f"带走{target_id}号")

            self.player_analyses[player_id] = analysis

    def _evaluate_vote(self, voter: PlayerAnalysis, target_id: int) -> None:
        """评估投票"""
        if not self.record:
            return

        target_info = self.record.players.get(str(target_id), {})
        target_role = target_info.get("role_type", "unknown")
        if target_role == "unknown":
            return

        target_faction = RoleType(target_role).faction.value

        # 判断投票是否正确
        if voter.faction == Faction.WEREWOLF.value:
            # 狼人投给好人是正确的
            if target_faction == Faction.VILLAGER.value:
                voter.correct_votes += 1
            else:
                voter.wrong_votes += 1
        else:
            # 好人投给狼人是正确的
            if target_faction == Faction.WEREWOLF.value:
                voter.correct_votes += 1
            else:
                voter.wrong_votes += 1

    def _find_key_moments(self) -> None:
        """寻找关键时刻"""
        if not self.record:
            return

        self.key_moments = []

        for event in self.record.events:
            moment = self._check_key_moment(event)
            if moment:
                self.key_moments.append(moment)

        # 按重要性排序
        self.key_moments.sort(key=lambda m: m.importance, reverse=True)

    def _check_key_moment(self, event: GameEvent) -> Optional[KeyMoment]:
        """检查是否是关键时刻"""
        event_type = event.event_type
        data = event.data

        # 预言家查到狼人
        if event_type == RecordEventType.SEER_CHECK:
            if data.get("result") == "狼人":
                seer_id = data.get("seer_id")
                target_id = data.get("target_id")
                return KeyMoment(
                    round_number=event.round_number,
                    phase=event.phase,
                    description=f"预言家({seer_id}号)查出{target_id}号是狼人",
                    impact="获得关键情报",
                    players_involved=[seer_id, target_id],
                    importance=8,
                )

        # 女巫救人成功
        elif event_type == RecordEventType.WITCH_SAVE:
            if data.get("used"):
                witch_id = data.get("witch_id")
                target_id = data.get("target_id")
                return KeyMoment(
                    round_number=event.round_number,
                    phase=event.phase,
                    description=f"女巫({witch_id}号)救了{target_id}号",
                    impact="阻止了狼人击杀",
                    players_involved=[witch_id, target_id],
                    importance=7,
                )

        # 女巫毒人
        elif event_type == RecordEventType.WITCH_POISON:
            if data.get("used"):
                witch_id = data.get("witch_id")
                target_id = data.get("target_id")

                # 检查毒的是不是狼人
                target_info = self.record.players.get(str(target_id), {})
                target_role = target_info.get("role_type", "unknown")
                is_wolf = target_role == "werewolf"

                return KeyMoment(
                    round_number=event.round_number,
                    phase=event.phase,
                    description=f"女巫({witch_id}号)毒死了{target_id}号",
                    impact="成功击杀狼人" if is_wolf else "误杀好人",
                    players_involved=[witch_id, target_id],
                    importance=9 if is_wolf else 8,
                )

        # 猎人开枪
        elif event_type == RecordEventType.HUNTER_SHOT:
            if data.get("target_id"):
                hunter_id = data.get("hunter_id")
                target_id = data.get("target_id")

                target_info = self.record.players.get(str(target_id), {})
                target_role = target_info.get("role_type", "unknown")
                is_wolf = target_role == "werewolf"

                return KeyMoment(
                    round_number=event.round_number,
                    phase=event.phase,
                    description=f"猎人({hunter_id}号)开枪带走了{target_id}号",
                    impact="成功击杀狼人" if is_wolf else "误杀好人",
                    players_involved=[hunter_id, target_id],
                    importance=8 if is_wolf else 6,
                )

        # 投票出局
        elif event_type == RecordEventType.VOTE_RESULT:
            executed_id = data.get("executed_id")
            if executed_id:
                executed_info = self.record.players.get(str(executed_id), {})
                executed_role = executed_info.get("role_type", "unknown")
                is_wolf = executed_role == "werewolf"

                return KeyMoment(
                    round_number=event.round_number,
                    phase=event.phase,
                    description=f"{executed_id}号被投票出局",
                    impact="成功处决狼人" if is_wolf else "处决了好人",
                    players_involved=[executed_id],
                    importance=7 if is_wolf else 6,
                )

        # 警长当选
        elif event_type == RecordEventType.SHERIFF_ELECTED:
            sheriff_id = data.get("sheriff_id")
            sheriff_info = self.record.players.get(str(sheriff_id), {})
            sheriff_role = sheriff_info.get("role_type", "unknown")
            is_wolf = sheriff_role == "werewolf"

            return KeyMoment(
                round_number=event.round_number,
                phase=event.phase,
                description=f"{sheriff_id}号当选警长",
                impact="狼人掌握话语权" if is_wolf else "好人获得优势",
                players_involved=[sheriff_id],
                importance=7,
            )

        return None

    def _evaluate_performances(self) -> None:
        """评估玩家表现"""
        if not self.record:
            return

        winner = self.record.winner
        winning_faction = Faction.WEREWOLF.value if winner == "werewolf_win" else Faction.VILLAGER.value

        for player_id, analysis in self.player_analyses.items():
            score = 50.0  # 基础分

            # 投票准确性
            total_votes = analysis.correct_votes + analysis.wrong_votes
            if total_votes > 0:
                accuracy = analysis.correct_votes / total_votes
                score += accuracy * 20

            # 技能使用
            score += len(analysis.abilities_used) * 5

            # 阵营胜利奖励
            if analysis.faction == winning_faction:
                score += 10

            # 发言活跃度
            if analysis.speech_count > 0:
                score += min(analysis.speech_count * 2, 10)

            analysis.performance_score = min(score, 100)

            # 添加评价
            if analysis.correct_votes > analysis.wrong_votes:
                analysis.notes.append("投票判断准确")
            elif analysis.wrong_votes > analysis.correct_votes:
                analysis.notes.append("投票判断失误较多")

            if len(analysis.abilities_used) > 0:
                analysis.notes.append(f"使用了{len(analysis.abilities_used)}次技能")

    def show_key_moments(self, top_n: int = 5) -> None:
        """显示关键时刻"""
        self.console.print(Panel(
            f"[bold]游戏关键时刻 Top {top_n}[/bold]",
            border_style="yellow"
        ))

        for i, moment in enumerate(self.key_moments[:top_n], 1):
            self.console.print(f"\n[bold]{i}. 第{moment.round_number}回合 - {moment.phase}[/bold]")
            self.console.print(f"   {moment.description}")
            self.console.print(f"   [dim]影响: {moment.impact}[/dim]")

    def show_player_performances(self) -> None:
        """显示玩家表现排名"""
        table = Table(title="玩家表现排名", show_header=True, header_style="bold")
        table.add_column("排名", justify="center", width=6)
        table.add_column("玩家", justify="left", width=15)
        table.add_column("角色", justify="center", width=10)
        table.add_column("得分", justify="right", width=8)
        table.add_column("投票准确率", justify="right", width=12)
        table.add_column("备注", justify="left", width=25)

        sorted_players = sorted(
            self.player_analyses.values(),
            key=lambda x: x.performance_score,
            reverse=True
        )

        for i, analysis in enumerate(sorted_players, 1):
            total_votes = analysis.correct_votes + analysis.wrong_votes
            accuracy = f"{analysis.correct_votes}/{total_votes}" if total_votes > 0 else "-"

            notes = ", ".join(analysis.notes[:2]) if analysis.notes else "-"

            table.add_row(
                str(i),
                f"{analysis.player_id}号 {analysis.name}",
                analysis.role,
                f"{analysis.performance_score:.1f}",
                accuracy,
                notes,
            )

        self.console.print(table)

    def generate_report(self) -> str:
        """生成文字报告"""
        if not self.record:
            return "无游戏记录"

        lines = []
        lines.append("=" * 50)
        lines.append("游戏分析报告")
        lines.append("=" * 50)

        # 基本信息
        lines.append(f"\n游戏ID: {self.record.game_id}")
        lines.append(f"胜利方: {'狼人阵营' if self.record.winner == 'werewolf_win' else '好人阵营'}")
        lines.append(f"总回合数: {len(self.record.round_summaries)}")

        # 关键时刻
        lines.append("\n关键时刻:")
        for i, moment in enumerate(self.key_moments[:5], 1):
            lines.append(f"  {i}. [{moment.round_number}回合] {moment.description}")
            lines.append(f"     影响: {moment.impact}")

        # 玩家表现
        lines.append("\n玩家表现TOP3:")
        sorted_players = sorted(
            self.player_analyses.values(),
            key=lambda x: x.performance_score,
            reverse=True
        )
        for i, analysis in enumerate(sorted_players[:3], 1):
            lines.append(f"  {i}. {analysis.player_id}号 {analysis.name} ({analysis.role}) - {analysis.performance_score:.1f}分")

        lines.append("\n" + "=" * 50)

        return "\n".join(lines)
