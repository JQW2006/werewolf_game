"""
游戏记录系统
记录游戏中的所有事件，用于复盘和分析
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
from datetime import datetime
from enum import Enum
import json


class RecordEventType(Enum):
    """记录事件类型"""
    # 游戏流程
    GAME_START = "game_start"
    GAME_END = "game_end"
    ROUND_START = "round_start"
    PHASE_CHANGE = "phase_change"

    # 角色行动
    WOLF_KILL = "wolf_kill"
    SEER_CHECK = "seer_check"
    WITCH_SAVE = "witch_save"
    WITCH_POISON = "witch_poison"
    GUARD_PROTECT = "guard_protect"
    HUNTER_SHOT = "hunter_shot"

    # 白天事件
    DEATH_ANNOUNCE = "death_announce"
    SPEECH = "speech"
    VOTE = "vote"
    VOTE_RESULT = "vote_result"
    EXECUTION = "execution"
    LAST_WORDS = "last_words"

    # 警长系统
    SHERIFF_CAMPAIGN = "sheriff_campaign"
    SHERIFF_SPEECH = "sheriff_speech"
    SHERIFF_VOTE = "sheriff_vote"
    SHERIFF_ELECTED = "sheriff_elected"
    SHERIFF_TRANSFER = "sheriff_transfer"

    # 其他
    PLAYER_DEATH = "player_death"
    WIN_CHECK = "win_check"


@dataclass
class GameEvent:
    """游戏事件"""
    event_type: RecordEventType
    round_number: int
    phase: str
    timestamp: datetime = field(default_factory=datetime.now)
    data: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "event_type": self.event_type.value,
            "round_number": self.round_number,
            "phase": self.phase,
            "timestamp": self.timestamp.isoformat(),
            "data": self.data,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "GameEvent":
        """从字典创建"""
        return cls(
            event_type=RecordEventType(data["event_type"]),
            round_number=data["round_number"],
            phase=data["phase"],
            timestamp=datetime.fromisoformat(data["timestamp"]),
            data=data.get("data", {}),
        )


@dataclass
class RoundSummary:
    """回合总结"""
    round_number: int
    night_deaths: List[Dict[str, Any]] = field(default_factory=list)
    day_deaths: List[Dict[str, Any]] = field(default_factory=list)
    votes: Dict[int, Optional[int]] = field(default_factory=dict)
    executed_player: Optional[int] = None
    key_events: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "round_number": self.round_number,
            "night_deaths": self.night_deaths,
            "day_deaths": self.day_deaths,
            "votes": {str(k): v for k, v in self.votes.items()},
            "executed_player": self.executed_player,
            "key_events": self.key_events,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "RoundSummary":
        """从字典创建"""
        return cls(
            round_number=data["round_number"],
            night_deaths=data.get("night_deaths", []),
            day_deaths=data.get("day_deaths", []),
            votes={int(k): v for k, v in data.get("votes", {}).items()},
            executed_player=data.get("executed_player"),
            key_events=data.get("key_events", []),
        )


class GameRecord:
    """
    游戏记录器

    记录游戏中所有事件，支持：
    - 实时记录事件
    - 生成回合总结
    - 导出为可复盘格式
    """

    def __init__(self):
        self.game_id: str = ""
        self.start_time: Optional[datetime] = None
        self.end_time: Optional[datetime] = None

        # 玩家信息
        self.players: Dict[int, Dict[str, Any]] = {}
        self.human_player_id: Optional[int] = None

        # 事件记录
        self.events: List[GameEvent] = []

        # 回合总结
        self.round_summaries: List[RoundSummary] = []
        self._current_round_summary: Optional[RoundSummary] = None

        # 游戏结果
        self.winner: Optional[str] = None
        self.final_stats: Dict[str, Any] = {}

    def start_game(
        self,
        game_id: str,
        players: Dict[int, Dict[str, Any]],
        human_player_id: Optional[int] = None,
    ) -> None:
        """
        开始游戏记录

        Args:
            game_id: 游戏ID
            players: 玩家信息字典
            human_player_id: 人类玩家ID
        """
        self.game_id = game_id
        self.start_time = datetime.now()
        self.players = players
        self.human_player_id = human_player_id

        self._add_event(
            RecordEventType.GAME_START,
            round_number=0,
            phase="INIT",
            data={
                "game_id": game_id,
                "player_count": len(players),
                "human_player_id": human_player_id,
            }
        )

    def end_game(self, winner: str, stats: Dict[str, Any] = None) -> None:
        """
        结束游戏记录

        Args:
            winner: 获胜方
            stats: 游戏统计
        """
        self.end_time = datetime.now()
        self.winner = winner
        self.final_stats = stats or {}

        # 完成当前回合总结
        if self._current_round_summary:
            self.round_summaries.append(self._current_round_summary)
            self._current_round_summary = None

        self._add_event(
            RecordEventType.GAME_END,
            round_number=len(self.round_summaries),
            phase="GAME_END",
            data={
                "winner": winner,
                "duration_seconds": (self.end_time - self.start_time).total_seconds() if self.start_time else 0,
                "total_rounds": len(self.round_summaries),
                "stats": stats,
            }
        )

    def start_round(self, round_number: int) -> None:
        """开始新回合"""
        # 保存上一回合总结
        if self._current_round_summary:
            self.round_summaries.append(self._current_round_summary)

        self._current_round_summary = RoundSummary(round_number=round_number)

        self._add_event(
            RecordEventType.ROUND_START,
            round_number=round_number,
            phase="NIGHT_START",
            data={}
        )

    def record_phase_change(self, from_phase: str, to_phase: str, round_number: int) -> None:
        """记录阶段变化"""
        self._add_event(
            RecordEventType.PHASE_CHANGE,
            round_number=round_number,
            phase=to_phase,
            data={
                "from_phase": from_phase,
                "to_phase": to_phase,
            }
        )

    # ========== 夜晚行动记录 ==========

    def record_wolf_kill(
        self,
        round_number: int,
        wolves: List[int],
        target_id: int,
    ) -> None:
        """记录狼人杀人"""
        self._add_event(
            RecordEventType.WOLF_KILL,
            round_number=round_number,
            phase="WOLF_ACTION",
            data={
                "wolves": wolves,
                "target_id": target_id,
            }
        )

    def record_seer_check(
        self,
        round_number: int,
        seer_id: int,
        target_id: int,
        result: str,
    ) -> None:
        """记录预言家查验"""
        self._add_event(
            RecordEventType.SEER_CHECK,
            round_number=round_number,
            phase="SEER_ACTION",
            data={
                "seer_id": seer_id,
                "target_id": target_id,
                "result": result,
            }
        )

    def record_witch_save(
        self,
        round_number: int,
        witch_id: int,
        target_id: int,
        used: bool,
    ) -> None:
        """记录女巫救人"""
        self._add_event(
            RecordEventType.WITCH_SAVE,
            round_number=round_number,
            phase="WITCH_ACTION",
            data={
                "witch_id": witch_id,
                "target_id": target_id,
                "used": used,
            }
        )

    def record_witch_poison(
        self,
        round_number: int,
        witch_id: int,
        target_id: Optional[int],
        used: bool,
    ) -> None:
        """记录女巫毒人"""
        self._add_event(
            RecordEventType.WITCH_POISON,
            round_number=round_number,
            phase="WITCH_ACTION",
            data={
                "witch_id": witch_id,
                "target_id": target_id,
                "used": used,
            }
        )

    def record_guard_protect(
        self,
        round_number: int,
        guard_id: int,
        target_id: Optional[int],
    ) -> None:
        """记录守卫守护"""
        self._add_event(
            RecordEventType.GUARD_PROTECT,
            round_number=round_number,
            phase="GUARD_ACTION",
            data={
                "guard_id": guard_id,
                "target_id": target_id,
            }
        )

    def record_hunter_shot(
        self,
        round_number: int,
        hunter_id: int,
        target_id: Optional[int],
        phase: str,
    ) -> None:
        """记录猎人开枪"""
        self._add_event(
            RecordEventType.HUNTER_SHOT,
            round_number=round_number,
            phase=phase,
            data={
                "hunter_id": hunter_id,
                "target_id": target_id,
            }
        )

        if self._current_round_summary and target_id:
            self._current_round_summary.key_events.append(
                f"猎人{hunter_id}号开枪带走了{target_id}号"
            )

    # ========== 白天事件记录 ==========

    def record_death_announce(
        self,
        round_number: int,
        deaths: List[Dict[str, Any]],
    ) -> None:
        """记录死亡公告"""
        self._add_event(
            RecordEventType.DEATH_ANNOUNCE,
            round_number=round_number,
            phase="DEATH_ANNOUNCE",
            data={"deaths": deaths}
        )

        if self._current_round_summary:
            self._current_round_summary.night_deaths = deaths

    def record_speech(
        self,
        round_number: int,
        speaker_id: int,
        content: str,
        phase: str,
    ) -> None:
        """记录发言"""
        self._add_event(
            RecordEventType.SPEECH,
            round_number=round_number,
            phase=phase,
            data={
                "speaker_id": speaker_id,
                "content": content,
            }
        )

    def record_vote(
        self,
        round_number: int,
        voter_id: int,
        target_id: Optional[int],
        weight: float = 1.0,
        phase: str = "VOTE",
    ) -> None:
        """记录投票"""
        self._add_event(
            RecordEventType.VOTE,
            round_number=round_number,
            phase=phase,
            data={
                "voter_id": voter_id,
                "target_id": target_id,
                "weight": weight,
            }
        )

        if self._current_round_summary:
            self._current_round_summary.votes[voter_id] = target_id

    def record_vote_result(
        self,
        round_number: int,
        vote_counts: Dict[int, float],
        executed_id: Optional[int],
        is_tie: bool,
    ) -> None:
        """记录投票结果"""
        self._add_event(
            RecordEventType.VOTE_RESULT,
            round_number=round_number,
            phase="VOTE_RESULT",
            data={
                "vote_counts": {str(k): v for k, v in vote_counts.items()},
                "executed_id": executed_id,
                "is_tie": is_tie,
            }
        )

        if self._current_round_summary:
            self._current_round_summary.executed_player = executed_id

    def record_last_words(
        self,
        round_number: int,
        player_id: int,
        content: str,
    ) -> None:
        """记录遗言"""
        self._add_event(
            RecordEventType.LAST_WORDS,
            round_number=round_number,
            phase="LAST_WORDS",
            data={
                "player_id": player_id,
                "content": content,
            }
        )

    def record_player_death(
        self,
        round_number: int,
        player_id: int,
        reason: str,
        phase: str,
    ) -> None:
        """记录玩家死亡"""
        self._add_event(
            RecordEventType.PLAYER_DEATH,
            round_number=round_number,
            phase=phase,
            data={
                "player_id": player_id,
                "reason": reason,
            }
        )

        if self._current_round_summary:
            death_info = {
                "player_id": player_id,
                "reason": reason,
            }
            if "night" in phase.lower() or phase in ["WOLF_ACTION", "WITCH_ACTION"]:
                self._current_round_summary.night_deaths.append(death_info)
            else:
                self._current_round_summary.day_deaths.append(death_info)

    # ========== 警长系统记录 ==========

    def record_sheriff_campaign(
        self,
        round_number: int,
        candidates: List[int],
    ) -> None:
        """记录警长竞选"""
        self._add_event(
            RecordEventType.SHERIFF_CAMPAIGN,
            round_number=round_number,
            phase="SHERIFF_ELECT",
            data={"candidates": candidates}
        )

    def record_sheriff_speech(
        self,
        round_number: int,
        speaker_id: int,
        content: str,
    ) -> None:
        """记录竞选发言"""
        self._add_event(
            RecordEventType.SHERIFF_SPEECH,
            round_number=round_number,
            phase="SHERIFF_SPEECH",
            data={
                "speaker_id": speaker_id,
                "content": content,
            }
        )

    def record_sheriff_vote(
        self,
        round_number: int,
        voter_id: int,
        target_id: Optional[int],
    ) -> None:
        """记录警长投票"""
        self._add_event(
            RecordEventType.SHERIFF_VOTE,
            round_number=round_number,
            phase="SHERIFF_VOTE",
            data={
                "voter_id": voter_id,
                "target_id": target_id,
            }
        )

    def record_sheriff_elected(
        self,
        round_number: int,
        sheriff_id: int,
        vote_counts: Dict[int, int],
    ) -> None:
        """记录警长当选"""
        self._add_event(
            RecordEventType.SHERIFF_ELECTED,
            round_number=round_number,
            phase="SHERIFF_VOTE",
            data={
                "sheriff_id": sheriff_id,
                "vote_counts": {str(k): v for k, v in vote_counts.items()},
            }
        )

        if self._current_round_summary:
            self._current_round_summary.key_events.append(
                f"{sheriff_id}号当选警长"
            )

    def record_sheriff_transfer(
        self,
        round_number: int,
        from_player: int,
        to_player: Optional[int],
    ) -> None:
        """记录警徽移交"""
        self._add_event(
            RecordEventType.SHERIFF_TRANSFER,
            round_number=round_number,
            phase="LAST_WORDS",
            data={
                "from_player": from_player,
                "to_player": to_player,
            }
        )

        if self._current_round_summary:
            if to_player:
                self._current_round_summary.key_events.append(
                    f"{from_player}号将警徽移交给{to_player}号"
                )
            else:
                self._current_round_summary.key_events.append(
                    f"{from_player}号撕毁了警徽"
                )

    # ========== 辅助方法 ==========

    def _add_event(
        self,
        event_type: RecordEventType,
        round_number: int,
        phase: str,
        data: Dict[str, Any],
    ) -> None:
        """添加事件"""
        event = GameEvent(
            event_type=event_type,
            round_number=round_number,
            phase=phase,
            data=data,
        )
        self.events.append(event)

    def get_events_by_round(self, round_number: int) -> List[GameEvent]:
        """获取某回合的所有事件"""
        return [e for e in self.events if e.round_number == round_number]

    def get_events_by_type(self, event_type: RecordEventType) -> List[GameEvent]:
        """获取某类型的所有事件"""
        return [e for e in self.events if e.event_type == event_type]

    def get_events_by_player(self, player_id: int) -> List[GameEvent]:
        """获取与某玩家相关的所有事件"""
        result = []
        for event in self.events:
            data = event.data
            if (
                data.get("player_id") == player_id or
                data.get("target_id") == player_id or
                data.get("speaker_id") == player_id or
                data.get("voter_id") == player_id or
                data.get("seer_id") == player_id or
                data.get("witch_id") == player_id or
                data.get("guard_id") == player_id or
                data.get("hunter_id") == player_id or
                player_id in data.get("wolves", []) or
                player_id in data.get("candidates", [])
            ):
                result.append(event)
        return result

    def get_player_role(self, player_id: int) -> Optional[str]:
        """获取玩家角色"""
        player_info = self.players.get(player_id, {})
        return player_info.get("role_type")

    def get_death_records(self) -> List[Dict[str, Any]]:
        """获取所有死亡记录"""
        death_records = []
        for event in self.events:
            if event.event_type == RecordEventType.PLAYER_DEATH:
                death_records.append({
                    "round": event.round_number,
                    "player_id": event.data.get("player_id"),
                    "reason": event.data.get("reason", "未知"),
                })
        return death_records

    def generate_statistics(self) -> Dict[str, Any]:
        """生成游戏统计"""
        stats = {
            "total_rounds": len(self.round_summaries),
            "total_events": len(self.events),
            "winner": self.winner,
            "duration": None,
            "death_summary": {
                "wolf_kills": 0,
                "votes": 0,
                "witch_poison": 0,
                "hunter_shot": 0,
            },
            "player_stats": {},
        }

        if self.start_time and self.end_time:
            stats["duration"] = (self.end_time - self.start_time).total_seconds()

        # 统计死亡
        for event in self.events:
            if event.event_type == RecordEventType.PLAYER_DEATH:
                reason = event.data.get("reason", "")
                if "wolf" in reason.lower():
                    stats["death_summary"]["wolf_kills"] += 1
                elif "vote" in reason.lower():
                    stats["death_summary"]["votes"] += 1
                elif "poison" in reason.lower():
                    stats["death_summary"]["witch_poison"] += 1
                elif "hunter" in reason.lower():
                    stats["death_summary"]["hunter_shot"] += 1

        # 玩家统计
        for player_id, player_info in self.players.items():
            player_events = self.get_events_by_player(player_id)
            speeches = [e for e in player_events if e.event_type == RecordEventType.SPEECH]
            votes = [e for e in player_events if e.event_type == RecordEventType.VOTE and e.data.get("voter_id") == player_id]

            stats["player_stats"][player_id] = {
                "name": player_info.get("name", f"玩家{player_id}"),
                "role": player_info.get("role_type"),
                "speech_count": len(speeches),
                "vote_count": len(votes),
            }

        return stats

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "game_id": self.game_id,
            "start_time": self.start_time.isoformat() if self.start_time else None,
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "players": self.players,
            "human_player_id": self.human_player_id,
            "events": [e.to_dict() for e in self.events],
            "round_summaries": [s.to_dict() for s in self.round_summaries],
            "winner": self.winner,
            "final_stats": self.final_stats,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "GameRecord":
        """从字典创建"""
        record = cls()
        record.game_id = data["game_id"]
        record.start_time = datetime.fromisoformat(data["start_time"]) if data.get("start_time") else None
        record.end_time = datetime.fromisoformat(data["end_time"]) if data.get("end_time") else None
        record.players = data.get("players", {})
        record.human_player_id = data.get("human_player_id")
        record.events = [GameEvent.from_dict(e) for e in data.get("events", [])]
        record.round_summaries = [RoundSummary.from_dict(s) for s in data.get("round_summaries", [])]
        record.winner = data.get("winner")
        record.final_stats = data.get("final_stats", {})
        return record

    def to_json(self) -> str:
        """转换为JSON字符串"""
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)

    @classmethod
    def from_json(cls, json_str: str) -> "GameRecord":
        """从JSON字符串创建"""
        return cls.from_dict(json.loads(json_str))
