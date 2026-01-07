"""
玩家画像模块

用于追踪和分析其他玩家的行为模式
"""
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
from datetime import datetime
from enum import Enum


class SuspicionLevel(Enum):
    """怀疑程度"""
    CONFIRMED_WOLF = "confirmed_wolf"       # 确认狼人
    HIGHLY_SUSPECT = "highly_suspect"       # 高度怀疑
    SUSPECT = "suspect"                     # 怀疑
    NEUTRAL = "neutral"                     # 中立
    LIKELY_GOOD = "likely_good"             # 可能好人
    CONFIRMED_GOOD = "confirmed_good"       # 确认好人
    UNKNOWN = "unknown"                     # 未知

    @property
    def score(self) -> float:
        """获取数值化的怀疑分数 (-1.0 到 1.0)"""
        scores = {
            SuspicionLevel.CONFIRMED_WOLF: 1.0,
            SuspicionLevel.HIGHLY_SUSPECT: 0.7,
            SuspicionLevel.SUSPECT: 0.4,
            SuspicionLevel.NEUTRAL: 0.0,
            SuspicionLevel.LIKELY_GOOD: -0.4,
            SuspicionLevel.CONFIRMED_GOOD: -1.0,
            SuspicionLevel.UNKNOWN: 0.0,
        }
        return scores.get(self, 0.0)


@dataclass
class BehaviorRecord:
    """行为记录"""
    round_number: int
    phase: str                   # 阶段
    behavior_type: str           # 行为类型
    description: str             # 行为描述
    target_id: Optional[int] = None  # 目标玩家
    impact: str = ""             # 行为影响评估
    timestamp: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "round_number": self.round_number,
            "phase": self.phase,
            "behavior_type": self.behavior_type,
            "description": self.description,
            "target_id": self.target_id,
            "impact": self.impact,
            "timestamp": self.timestamp.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "BehaviorRecord":
        """从字典创建"""
        data = data.copy()
        if isinstance(data.get("timestamp"), str):
            data["timestamp"] = datetime.fromisoformat(data["timestamp"])
        return cls(**data)


@dataclass
class SpeechRecord:
    """发言记录"""
    round_number: int
    phase: str
    content: str                 # 发言内容
    key_points: List[str] = field(default_factory=list)  # 关键点提取
    claims: List[str] = field(default_factory=list)      # 声称的信息
    accusations: List[int] = field(default_factory=list)  # 指控的玩家
    defenses: List[int] = field(default_factory=list)     # 为谁辩护
    timestamp: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "round_number": self.round_number,
            "phase": self.phase,
            "content": self.content,
            "key_points": self.key_points,
            "claims": self.claims,
            "accusations": self.accusations,
            "defenses": self.defenses,
            "timestamp": self.timestamp.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SpeechRecord":
        """从字典创建"""
        data = data.copy()
        if isinstance(data.get("timestamp"), str):
            data["timestamp"] = datetime.fromisoformat(data["timestamp"])
        return cls(**data)


@dataclass
class VoteRecord:
    """投票记录"""
    round_number: int
    vote_type: str               # 投票类型（处决/警长）
    voted_for: Optional[int]     # 投给谁
    reason: str = ""             # 投票原因（如果说明了）
    timestamp: datetime = field(default_factory=datetime.now)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "round_number": self.round_number,
            "vote_type": self.vote_type,
            "voted_for": self.voted_for,
            "reason": self.reason,
            "timestamp": self.timestamp.isoformat(),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "VoteRecord":
        """从字典创建"""
        data = data.copy()
        if isinstance(data.get("timestamp"), str):
            data["timestamp"] = datetime.fromisoformat(data["timestamp"])
        return cls(**data)


@dataclass
class PlayerProfile:
    """
    玩家画像

    追踪单个玩家的所有行为和推测
    """
    player_id: int
    player_name: str

    # 身份推测
    claimed_role: Optional[str] = None           # 声称的角色
    suspected_role: Optional[str] = None         # 推测的角色
    confirmed_role: Optional[str] = None         # 确认的角色
    suspicion_level: SuspicionLevel = SuspicionLevel.UNKNOWN

    # 阵营推测 (werewolf/villager/unknown)
    suspected_faction: str = "unknown"

    # 信任度 (-1.0 到 1.0, 负数表示怀疑是狼)
    trust_score: float = 0.0

    # 行为记录
    behaviors: List[BehaviorRecord] = field(default_factory=list)
    speeches: List[SpeechRecord] = field(default_factory=list)
    votes: List[VoteRecord] = field(default_factory=list)

    # 关系网络
    allies: List[int] = field(default_factory=list)          # 疑似同伙
    enemies: List[int] = field(default_factory=list)         # 对立关系
    defended_by: List[int] = field(default_factory=list)     # 谁保护过他
    accused_by: List[int] = field(default_factory=list)      # 谁指控过他

    # 行为模式分析
    aggression_score: float = 0.5       # 攻击性评估
    activity_score: float = 0.5         # 活跃度评估
    consistency_score: float = 0.5      # 言行一致性
    influence_score: float = 0.5        # 影响力评估

    # 备注
    notes: List[str] = field(default_factory=list)

    # 存活状态
    is_alive: bool = True
    death_round: Optional[int] = None
    death_reason: Optional[str] = None

    def add_behavior(self, behavior: BehaviorRecord) -> None:
        """添加行为记录"""
        self.behaviors.append(behavior)
        self._update_behavior_scores()

    def add_speech(self, speech: SpeechRecord) -> None:
        """添加发言记录"""
        self.speeches.append(speech)
        # 更新指控/辩护关系
        for accused_id in speech.accusations:
            if accused_id not in self.enemies:
                self.enemies.append(accused_id)
        for defended_id in speech.defenses:
            if defended_id not in self.allies:
                self.allies.append(defended_id)

    def add_vote(self, vote: VoteRecord) -> None:
        """添加投票记录"""
        self.votes.append(vote)

    def add_note(self, note: str) -> None:
        """添加备注"""
        self.notes.append(f"[Round ?] {note}")

    def claim_role(self, role: str) -> None:
        """记录声称的角色"""
        self.claimed_role = role

    def confirm_role(self, role: str, faction: str) -> None:
        """确认角色（如被预言家查验）"""
        self.confirmed_role = role
        self.suspected_faction = faction
        if faction == "werewolf":
            self.suspicion_level = SuspicionLevel.CONFIRMED_WOLF
            self.trust_score = -1.0
        else:
            self.suspicion_level = SuspicionLevel.CONFIRMED_GOOD
            self.trust_score = 1.0

    def update_suspicion(self, level: SuspicionLevel, reason: str = "") -> None:
        """更新怀疑程度"""
        self.suspicion_level = level
        self.trust_score = -level.score  # 怀疑分越高，信任度越低
        if reason:
            self.add_note(f"怀疑调整为{level.name}: {reason}")

    def mark_as_dead(self, round_number: int, reason: str) -> None:
        """标记死亡"""
        self.is_alive = False
        self.death_round = round_number
        self.death_reason = reason

    def get_vote_pattern(self) -> Dict[int, int]:
        """获取投票模式（统计投给每个玩家的次数）"""
        pattern: Dict[int, int] = {}
        for vote in self.votes:
            if vote.voted_for is not None:
                pattern[vote.voted_for] = pattern.get(vote.voted_for, 0) + 1
        return pattern

    def get_recent_speeches(self, limit: int = 3) -> List[SpeechRecord]:
        """获取最近的发言"""
        return self.speeches[-limit:] if self.speeches else []

    def get_speech_summary(self) -> str:
        """获取发言摘要"""
        if not self.speeches:
            return "暂无发言记录"

        summaries = []
        for speech in self.speeches[-3:]:  # 最近3条
            if speech.key_points:
                summaries.append(f"第{speech.round_number}轮: " + "; ".join(speech.key_points[:2]))
            else:
                # 截取发言开头
                content_preview = speech.content[:50] + "..." if len(speech.content) > 50 else speech.content
                summaries.append(f"第{speech.round_number}轮: {content_preview}")

        return "\n".join(summaries)

    def _update_behavior_scores(self) -> None:
        """根据行为记录更新评估分数"""
        if not self.behaviors:
            return

        # 统计攻击性行为
        aggressive_behaviors = sum(
            1 for b in self.behaviors
            if b.behavior_type in ["accusation", "challenge", "attack"]
        )
        total = len(self.behaviors)
        self.aggression_score = min(1.0, aggressive_behaviors / max(total, 1) + 0.3)

        # 活跃度
        self.activity_score = min(1.0, total / 10)

    def get_relationship_summary(self) -> str:
        """获取关系摘要"""
        parts = []
        if self.allies:
            parts.append(f"可能同伙: {self.allies}")
        if self.enemies:
            parts.append(f"对立玩家: {self.enemies}")
        if self.defended_by:
            parts.append(f"被保护: {self.defended_by}")
        if self.accused_by:
            parts.append(f"被指控: {self.accused_by}")
        return "; ".join(parts) if parts else "无明显关系"

    def get_profile_summary(self) -> str:
        """获取画像摘要（用于prompt）"""
        status = "存活" if self.is_alive else f"死亡(第{self.death_round}轮, {self.death_reason})"
        role_info = ""
        if self.confirmed_role:
            role_info = f"确认角色: {self.confirmed_role}"
        elif self.claimed_role:
            role_info = f"声称角色: {self.claimed_role}"
        elif self.suspected_role:
            role_info = f"推测角色: {self.suspected_role}"

        return f"""
【{self.player_id}号 {self.player_name}】
状态: {status}
{role_info}
怀疑程度: {self.suspicion_level.name}
信任度: {self.trust_score:.2f}
关系: {self.get_relationship_summary()}
"""

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典（用于存档）"""
        return {
            "player_id": self.player_id,
            "player_name": self.player_name,
            "claimed_role": self.claimed_role,
            "suspected_role": self.suspected_role,
            "confirmed_role": self.confirmed_role,
            "suspicion_level": self.suspicion_level.value,
            "suspected_faction": self.suspected_faction,
            "trust_score": self.trust_score,
            "behaviors": [b.to_dict() for b in self.behaviors],
            "speeches": [s.to_dict() for s in self.speeches],
            "votes": [v.to_dict() for v in self.votes],
            "allies": self.allies,
            "enemies": self.enemies,
            "defended_by": self.defended_by,
            "accused_by": self.accused_by,
            "aggression_score": self.aggression_score,
            "activity_score": self.activity_score,
            "consistency_score": self.consistency_score,
            "influence_score": self.influence_score,
            "notes": self.notes,
            "is_alive": self.is_alive,
            "death_round": self.death_round,
            "death_reason": self.death_reason,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "PlayerProfile":
        """从字典创建"""
        profile = cls(
            player_id=data["player_id"],
            player_name=data["player_name"],
        )
        profile.claimed_role = data.get("claimed_role")
        profile.suspected_role = data.get("suspected_role")
        profile.confirmed_role = data.get("confirmed_role")
        profile.suspicion_level = SuspicionLevel(data.get("suspicion_level", "unknown"))
        profile.suspected_faction = data.get("suspected_faction", "unknown")
        profile.trust_score = data.get("trust_score", 0.0)
        profile.behaviors = [BehaviorRecord.from_dict(b) for b in data.get("behaviors", [])]
        profile.speeches = [SpeechRecord.from_dict(s) for s in data.get("speeches", [])]
        profile.votes = [VoteRecord.from_dict(v) for v in data.get("votes", [])]
        profile.allies = data.get("allies", [])
        profile.enemies = data.get("enemies", [])
        profile.defended_by = data.get("defended_by", [])
        profile.accused_by = data.get("accused_by", [])
        profile.aggression_score = data.get("aggression_score", 0.5)
        profile.activity_score = data.get("activity_score", 0.5)
        profile.consistency_score = data.get("consistency_score", 0.5)
        profile.influence_score = data.get("influence_score", 0.5)
        profile.notes = data.get("notes", [])
        profile.is_alive = data.get("is_alive", True)
        profile.death_round = data.get("death_round")
        profile.death_reason = data.get("death_reason")
        return profile
