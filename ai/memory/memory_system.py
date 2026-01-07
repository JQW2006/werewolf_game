"""
记忆系统核心模块

管理AI玩家的所有记忆：短期记忆、长期记忆、玩家画像、推理结论等
"""
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any, Set
from datetime import datetime
from enum import Enum
import json

from .player_profile import (
    PlayerProfile,
    BehaviorRecord,
    SpeechRecord,
    VoteRecord,
    SuspicionLevel,
)


class MemoryType(Enum):
    """记忆类型"""
    EVENT = "event"              # 事件（死亡、投票结果等）
    SPEECH = "speech"            # 发言
    ACTION = "action"            # 行动（技能使用等）
    DEDUCTION = "deduction"      # 推理结论
    CLAIM = "claim"              # 身份声明
    FACT = "fact"                # 确认事实


class MemoryImportance(Enum):
    """记忆重要程度"""
    CRITICAL = 5                 # 关键（确认身份、关键证据）
    HIGH = 4                     # 重要（可疑行为、重要发言）
    MEDIUM = 3                   # 中等（普通发言）
    LOW = 2                      # 低（不重要细节）
    TRIVIAL = 1                  # 微不足道


@dataclass
class MemoryEntry:
    """记忆条目"""
    memory_id: int
    round_number: int
    phase: str
    memory_type: MemoryType
    content: str
    importance: MemoryImportance = MemoryImportance.MEDIUM
    related_players: List[int] = field(default_factory=list)
    tags: List[str] = field(default_factory=list)
    timestamp: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "memory_id": self.memory_id,
            "round_number": self.round_number,
            "phase": self.phase,
            "memory_type": self.memory_type.value,
            "content": self.content,
            "importance": self.importance.value,
            "related_players": self.related_players,
            "tags": self.tags,
            "timestamp": self.timestamp.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "MemoryEntry":
        """从字典创建"""
        return cls(
            memory_id=data["memory_id"],
            round_number=data["round_number"],
            phase=data["phase"],
            memory_type=MemoryType(data["memory_type"]),
            content=data["content"],
            importance=MemoryImportance(data["importance"]),
            related_players=data.get("related_players", []),
            tags=data.get("tags", []),
            timestamp=datetime.fromisoformat(data["timestamp"]) if isinstance(data.get("timestamp"), str) else datetime.now(),
        )

    def get_summary(self) -> str:
        """获取记忆摘要"""
        return f"[R{self.round_number}] {self.content}"


@dataclass
class KnownFact:
    """确定事实"""
    fact_type: str               # 事实类型
    content: str                 # 事实内容
    source: str                  # 来源（自己查验、别人声称等）
    confidence: float            # 置信度 (0.0-1.0)
    related_player: Optional[int] = None
    round_discovered: int = 1

    def to_dict(self) -> Dict[str, Any]:
        return {
            "fact_type": self.fact_type,
            "content": self.content,
            "source": self.source,
            "confidence": self.confidence,
            "related_player": self.related_player,
            "round_discovered": self.round_discovered,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "KnownFact":
        return cls(**data)


@dataclass
class Deduction:
    """推理结论"""
    conclusion: str              # 结论
    reasoning: str               # 推理过程
    confidence: float            # 置信度
    based_on: List[int] = field(default_factory=list)  # 基于哪些记忆ID
    round_made: int = 1

    def to_dict(self) -> Dict[str, Any]:
        return {
            "conclusion": self.conclusion,
            "reasoning": self.reasoning,
            "confidence": self.confidence,
            "based_on": self.based_on,
            "round_made": self.round_made,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Deduction":
        return cls(**data)


class MemorySystem:
    """
    AI记忆系统

    管理短期记忆、长期记忆、玩家画像和推理结论
    """

    def __init__(
        self,
        owner_id: int,
        short_term_limit: int = 50,
        long_term_limit: int = 200,
    ):
        """
        初始化记忆系统

        Args:
            owner_id: 拥有此记忆的玩家ID
            short_term_limit: 短期记忆条数上限
            long_term_limit: 长期记忆条数上限
        """
        self.owner_id = owner_id
        self.short_term_limit = short_term_limit
        self.long_term_limit = long_term_limit

        # 记忆存储
        self._memory_counter = 0
        self.short_term_memory: List[MemoryEntry] = []
        self.long_term_memory: List[MemoryEntry] = []

        # 玩家画像
        self.player_profiles: Dict[int, PlayerProfile] = {}

        # 确定事实和推理结论
        self.known_facts: List[KnownFact] = []
        self.deductions: List[Deduction] = []

        # 自己的角色信息
        self.my_role: Optional[str] = None
        self.my_faction: Optional[str] = None

        # 狼人同伴（仅狼人知道）
        self.wolf_teammates: List[int] = []

        # 当前回合
        self.current_round: int = 1

        # 死亡玩家追踪
        self.dead_players: Set[int] = set()

    def _next_memory_id(self) -> int:
        """生成下一个记忆ID"""
        self._memory_counter += 1
        return self._memory_counter

    def set_role(self, role: str, faction: str, wolf_teammates: Optional[List[int]] = None) -> None:
        """
        设置自己的角色信息

        Args:
            role: 角色类型
            faction: 阵营
            wolf_teammates: 狼人队友ID列表（仅狼人有）
        """
        self.my_role = role
        self.my_faction = faction
        if wolf_teammates:
            self.wolf_teammates = wolf_teammates
            # 将狼人队友标记为确认好人（对狼人来说）
            for wolf_id in wolf_teammates:
                if wolf_id in self.player_profiles:
                    self.player_profiles[wolf_id].confirm_role("werewolf", "werewolf")

    def init_player_profiles(self, players: List[Dict[str, Any]]) -> None:
        """
        初始化所有玩家画像

        Args:
            players: 玩家信息列表 [{"id": 1, "name": "玩家1"}, ...]
        """
        for player in players:
            player_id = player["id"]
            if player_id != self.owner_id:  # 不记录自己
                self.player_profiles[player_id] = PlayerProfile(
                    player_id=player_id,
                    player_name=player["name"],
                )

    def add_memory(
        self,
        content: str,
        memory_type: MemoryType,
        phase: str,
        importance: MemoryImportance = MemoryImportance.MEDIUM,
        related_players: Optional[List[int]] = None,
        tags: Optional[List[str]] = None,
    ) -> MemoryEntry:
        """
        添加新记忆

        Args:
            content: 记忆内容
            memory_type: 记忆类型
            phase: 当前阶段
            importance: 重要程度
            related_players: 相关玩家
            tags: 标签

        Returns:
            新创建的记忆条目
        """
        entry = MemoryEntry(
            memory_id=self._next_memory_id(),
            round_number=self.current_round,
            phase=phase,
            memory_type=memory_type,
            content=content,
            importance=importance,
            related_players=related_players or [],
            tags=tags or [],
        )

        # 添加到短期记忆
        self.short_term_memory.append(entry)

        # 如果超过限制，移动到长期记忆或丢弃
        self._manage_memory_overflow()

        return entry

    def _manage_memory_overflow(self) -> None:
        """管理记忆溢出"""
        # 短期记忆超限
        while len(self.short_term_memory) > self.short_term_limit:
            # 取出最老的记忆
            oldest = self.short_term_memory.pop(0)

            # 如果重要程度够高，保存到长期记忆
            if oldest.importance.value >= MemoryImportance.HIGH.value:
                self.long_term_memory.append(oldest)

        # 长期记忆超限
        while len(self.long_term_memory) > self.long_term_limit:
            # 移除重要程度最低的
            min_importance = min(self.long_term_memory, key=lambda m: m.importance.value)
            self.long_term_memory.remove(min_importance)

    def record_speech(
        self,
        speaker_id: int,
        content: str,
        phase: str,
        key_points: Optional[List[str]] = None,
        claims: Optional[List[str]] = None,
        accusations: Optional[List[int]] = None,
        defenses: Optional[List[int]] = None,
    ) -> None:
        """
        记录玩家发言

        Args:
            speaker_id: 发言者ID
            content: 发言内容
            phase: 当前阶段
            key_points: 关键点
            claims: 声称的信息
            accusations: 指控的玩家
            defenses: 为谁辩护
        """
        # 添加到记忆
        importance = MemoryImportance.MEDIUM
        if claims:
            importance = MemoryImportance.HIGH  # 有身份声称
        if accusations:
            importance = MemoryImportance.HIGH  # 有指控

        self.add_memory(
            content=f"[{speaker_id}号]: {content[:100]}...",
            memory_type=MemoryType.SPEECH,
            phase=phase,
            importance=importance,
            related_players=[speaker_id] + (accusations or []) + (defenses or []),
            tags=["speech"],
        )

        # 更新玩家画像
        if speaker_id in self.player_profiles:
            speech_record = SpeechRecord(
                round_number=self.current_round,
                phase=phase,
                content=content,
                key_points=key_points or [],
                claims=claims or [],
                accusations=accusations or [],
                defenses=defenses or [],
            )
            self.player_profiles[speaker_id].add_speech(speech_record)

            # 如果声称了角色
            if claims:
                for claim in claims:
                    if any(role in claim.lower() for role in ["预言家", "女巫", "守卫", "猎人", "村民"]):
                        self.player_profiles[speaker_id].claim_role(claim)

    def record_vote(
        self,
        voter_id: int,
        target_id: Optional[int],
        vote_type: str,
        phase: str,
        reason: str = "",
    ) -> None:
        """
        记录投票

        Args:
            voter_id: 投票者ID
            target_id: 被投票者ID
            vote_type: 投票类型
            phase: 当前阶段
            reason: 投票原因
        """
        target_str = f"投给{target_id}号" if target_id else "弃票"
        self.add_memory(
            content=f"{voter_id}号{target_str}",
            memory_type=MemoryType.ACTION,
            phase=phase,
            importance=MemoryImportance.MEDIUM,
            related_players=[voter_id] + ([target_id] if target_id else []),
            tags=["vote", vote_type],
        )

        # 更新玩家画像
        if voter_id in self.player_profiles:
            vote_record = VoteRecord(
                round_number=self.current_round,
                vote_type=vote_type,
                voted_for=target_id,
                reason=reason,
            )
            self.player_profiles[voter_id].add_vote(vote_record)

    def record_death(
        self,
        player_id: int,
        death_reason: str,
        phase: str,
    ) -> None:
        """
        记录死亡事件

        Args:
            player_id: 死亡玩家ID
            death_reason: 死亡原因
            phase: 当前阶段
        """
        self.dead_players.add(player_id)

        self.add_memory(
            content=f"{player_id}号死亡，原因：{death_reason}",
            memory_type=MemoryType.EVENT,
            phase=phase,
            importance=MemoryImportance.CRITICAL,
            related_players=[player_id],
            tags=["death", death_reason],
        )

        # 更新玩家画像
        if player_id in self.player_profiles:
            self.player_profiles[player_id].mark_as_dead(self.current_round, death_reason)

    def record_seer_check(
        self,
        target_id: int,
        result: str,
        phase: str,
    ) -> None:
        """
        记录预言家查验结果（仅预言家本人调用）

        Args:
            target_id: 被查验玩家ID
            result: 查验结果 ("werewolf" or "villager")
            phase: 当前阶段
        """
        faction = "狼人" if result == "werewolf" else "好人"

        self.add_memory(
            content=f"查验{target_id}号，结果：{faction}",
            memory_type=MemoryType.FACT,
            phase=phase,
            importance=MemoryImportance.CRITICAL,
            related_players=[target_id],
            tags=["seer_check", result],
        )

        # 添加确定事实
        self.known_facts.append(KnownFact(
            fact_type="identity",
            content=f"{target_id}号是{faction}",
            source="预言家查验",
            confidence=1.0,
            related_player=target_id,
            round_discovered=self.current_round,
        ))

        # 更新玩家画像
        if target_id in self.player_profiles:
            self.player_profiles[target_id].confirm_role(result, result)

    def add_deduction(
        self,
        conclusion: str,
        reasoning: str,
        confidence: float = 0.5,
        based_on: Optional[List[int]] = None,
    ) -> None:
        """
        添加推理结论

        Args:
            conclusion: 结论
            reasoning: 推理过程
            confidence: 置信度
            based_on: 基于哪些记忆ID
        """
        deduction = Deduction(
            conclusion=conclusion,
            reasoning=reasoning,
            confidence=confidence,
            based_on=based_on or [],
            round_made=self.current_round,
        )
        self.deductions.append(deduction)

        self.add_memory(
            content=f"推理: {conclusion}",
            memory_type=MemoryType.DEDUCTION,
            phase="analysis",
            importance=MemoryImportance.HIGH,
            tags=["deduction"],
        )

    def update_suspicion(
        self,
        player_id: int,
        level: SuspicionLevel,
        reason: str = "",
    ) -> None:
        """
        更新对某玩家的怀疑程度

        Args:
            player_id: 玩家ID
            level: 怀疑程度
            reason: 原因
        """
        if player_id in self.player_profiles:
            self.player_profiles[player_id].update_suspicion(level, reason)

    def advance_round(self) -> None:
        """进入下一回合"""
        self.current_round += 1

    def get_alive_player_ids(self) -> List[int]:
        """获取存活玩家ID列表"""
        return [
            pid for pid, profile in self.player_profiles.items()
            if profile.is_alive
        ]

    def get_suspicious_players(self, limit: int = 3) -> List[PlayerProfile]:
        """
        获取最可疑的玩家列表

        Args:
            limit: 返回数量限制

        Returns:
            按怀疑程度排序的玩家画像列表
        """
        alive_profiles = [
            p for p in self.player_profiles.values()
            if p.is_alive
        ]
        # 按信任度升序排列（越不信任越靠前）
        sorted_profiles = sorted(alive_profiles, key=lambda p: p.trust_score)
        return sorted_profiles[:limit]

    def get_trusted_players(self, limit: int = 3) -> List[PlayerProfile]:
        """
        获取最信任的玩家列表

        Args:
            limit: 返回数量限制

        Returns:
            按信任度排序的玩家画像列表
        """
        alive_profiles = [
            p for p in self.player_profiles.values()
            if p.is_alive
        ]
        # 按信任度降序排列
        sorted_profiles = sorted(alive_profiles, key=lambda p: p.trust_score, reverse=True)
        return sorted_profiles[:limit]

    def get_memory_summary(self, max_entries: int = 20) -> str:
        """
        获取记忆摘要（用于prompt）

        Args:
            max_entries: 最大条目数

        Returns:
            格式化的记忆摘要
        """
        # 合并短期和长期记忆，按重要性和时间排序
        all_memories = self.short_term_memory + self.long_term_memory
        sorted_memories = sorted(
            all_memories,
            key=lambda m: (m.importance.value, m.memory_id),
            reverse=True
        )

        # 取最重要的记忆
        selected = sorted_memories[:max_entries]
        # 按时间顺序输出
        selected.sort(key=lambda m: m.memory_id)

        lines = ["=== 重要记忆 ==="]
        for mem in selected:
            lines.append(mem.get_summary())

        return "\n".join(lines)

    def get_player_profiles_summary(self) -> str:
        """
        获取所有玩家画像摘要（用于prompt）

        Returns:
            格式化的玩家画像摘要
        """
        lines = ["=== 玩家分析 ==="]

        # 按怀疑程度分组显示
        for profile in sorted(
            self.player_profiles.values(),
            key=lambda p: (-p.suspicion_level.score, p.player_id)
        ):
            status = "💀" if not profile.is_alive else "👤"
            trust_bar = self._get_trust_bar(profile.trust_score)
            lines.append(f"{status} {profile.player_id}号 {profile.player_name}: {trust_bar} ({profile.suspicion_level.name})")

        return "\n".join(lines)

    def _get_trust_bar(self, trust_score: float) -> str:
        """生成信任度条形图"""
        # -1.0 到 1.0 映射到 0-10
        normalized = int((trust_score + 1) * 5)
        return "▓" * normalized + "░" * (10 - normalized)

    def get_known_facts_summary(self) -> str:
        """获取已知事实摘要"""
        if not self.known_facts:
            return "=== 已知事实 ===\n暂无确认信息"

        lines = ["=== 已知事实 ==="]
        for fact in self.known_facts:
            confidence_str = f"({fact.confidence*100:.0f}%)" if fact.confidence < 1.0 else ""
            lines.append(f"• {fact.content} {confidence_str} - {fact.source}")

        return "\n".join(lines)

    def get_deductions_summary(self) -> str:
        """获取推理结论摘要"""
        if not self.deductions:
            return ""

        lines = ["=== 推理结论 ==="]
        for ded in self.deductions[-5:]:  # 最近5条
            confidence_str = f"({ded.confidence*100:.0f}%置信度)"
            lines.append(f"• {ded.conclusion} {confidence_str}")

        return "\n".join(lines)

    def get_all_speeches_summary(self, max_per_round: int = 10) -> str:
        """
        获取所有轮次的所有玩家发言摘要

        Args:
            max_per_round: 每轮最多显示的发言数

        Returns:
            格式化的完整发言历史
        """
        # 收集所有玩家的发言，按轮次组织
        speeches_by_round: Dict[int, List[tuple]] = {}  # round -> [(player_id, player_name, content), ...]

        for player_id, profile in self.player_profiles.items():
            for speech in profile.speeches:
                round_num = speech.round_number
                if round_num not in speeches_by_round:
                    speeches_by_round[round_num] = []
                # 截取发言内容，避免过长
                content_preview = speech.content[:80] + "..." if len(speech.content) > 80 else speech.content
                speeches_by_round[round_num].append((player_id, profile.player_name, content_preview, speech.phase))

        if not speeches_by_round:
            return ""

        lines = ["=== 历史发言记录 ==="]
        for round_num in sorted(speeches_by_round.keys()):
            lines.append(f"\n--- 第{round_num}天 ---")
            speeches = speeches_by_round[round_num]
            # 按玩家编号排序
            speeches.sort(key=lambda x: x[0])
            for player_id, player_name, content, phase in speeches[:max_per_round]:
                phase_str = f"[{phase}]" if phase else ""
                lines.append(f"{player_id}号{phase_str}: {content}")

        return "\n".join(lines)

    def get_full_context(self) -> str:
        """
        获取完整上下文（用于prompt）

        Returns:
            格式化的完整记忆上下文
        """
        parts = [
            f"【你的身份】你是 {self.owner_id}号 玩家",
            f"当前回合: 第{self.current_round}天",
            f"我的角色: {self.my_role or '未知'}",
            f"我的阵营: {self.my_faction or '未知'}",
        ]

        if self.wolf_teammates:
            parts.append(f"狼人同伴: {self.wolf_teammates}")

        parts.append("")
        parts.append(self.get_known_facts_summary())
        parts.append("")
        parts.append(self.get_player_profiles_summary())
        parts.append("")

        # 添加历史发言记录
        speeches_summary = self.get_all_speeches_summary()
        if speeches_summary:
            parts.append(speeches_summary)
            parts.append("")

        parts.append(self.get_memory_summary())

        deductions = self.get_deductions_summary()
        if deductions:
            parts.append("")
            parts.append(deductions)

        return "\n".join(parts)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典（用于存档）"""
        return {
            "owner_id": self.owner_id,
            "current_round": self.current_round,
            "my_role": self.my_role,
            "my_faction": self.my_faction,
            "wolf_teammates": self.wolf_teammates,
            "memory_counter": self._memory_counter,
            "short_term_memory": [m.to_dict() for m in self.short_term_memory],
            "long_term_memory": [m.to_dict() for m in self.long_term_memory],
            "player_profiles": {
                str(pid): profile.to_dict()
                for pid, profile in self.player_profiles.items()
            },
            "known_facts": [f.to_dict() for f in self.known_facts],
            "deductions": [d.to_dict() for d in self.deductions],
            "dead_players": list(self.dead_players),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "MemorySystem":
        """从字典创建"""
        system = cls(
            owner_id=data["owner_id"],
        )
        system.current_round = data.get("current_round", 1)
        system.my_role = data.get("my_role")
        system.my_faction = data.get("my_faction")
        system.wolf_teammates = data.get("wolf_teammates", [])
        system._memory_counter = data.get("memory_counter", 0)
        system.short_term_memory = [
            MemoryEntry.from_dict(m) for m in data.get("short_term_memory", [])
        ]
        system.long_term_memory = [
            MemoryEntry.from_dict(m) for m in data.get("long_term_memory", [])
        ]
        system.player_profiles = {
            int(pid): PlayerProfile.from_dict(profile)
            for pid, profile in data.get("player_profiles", {}).items()
        }
        system.known_facts = [
            KnownFact.from_dict(f) for f in data.get("known_facts", [])
        ]
        system.deductions = [
            Deduction.from_dict(d) for d in data.get("deductions", [])
        ]
        system.dead_players = set(data.get("dead_players", []))
        return system
