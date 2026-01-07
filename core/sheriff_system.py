"""
警长系统
管理警长竞选、投票、移交等功能
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Dict, List, Optional, Any
import logging

if TYPE_CHECKING:
    from models.player import Player

logger = logging.getLogger(__name__)


@dataclass
class SheriffVoteResult:
    """警长投票结果"""
    elected_id: Optional[int] = None
    vote_counts: Dict[int, int] = field(default_factory=dict)
    is_tie: bool = False
    tie_candidates: List[int] = field(default_factory=list)


class SheriffSystem:
    """
    警长系统

    功能：
    - 管理警长竞选流程
    - 处理警长投票
    - 管理警徽移交
    - 维护警长状态
    """

    def __init__(self, vote_weight: float = 1.5):
        """
        初始化警长系统

        Args:
            vote_weight: 警长票权
        """
        self.vote_weight = vote_weight
        self.sheriff_id: Optional[int] = None
        self.candidates: List[int] = []
        self.votes: Dict[int, int] = {}  # voter_id -> candidate_id
        self._is_election_done: bool = False
        self._election_history: List[Dict[str, Any]] = []

    @property
    def is_election_done(self) -> bool:
        """是否已完成竞选"""
        return self._is_election_done

    @property
    def has_sheriff(self) -> bool:
        """是否有警长"""
        return self.sheriff_id is not None

    def start_election(self) -> None:
        """开始竞选"""
        self.candidates = []
        self.votes = {}
        logger.info("警长竞选开始")

    def register_candidate(self, player_id: int) -> bool:
        """
        注册竞选候选人

        Args:
            player_id: 玩家ID

        Returns:
            是否注册成功
        """
        if player_id not in self.candidates:
            self.candidates.append(player_id)
            logger.info(f"玩家 {player_id} 参与警长竞选")
            return True
        return False

    def withdraw_candidate(self, player_id: int) -> bool:
        """
        退出竞选

        Args:
            player_id: 玩家ID

        Returns:
            是否退出成功
        """
        if player_id in self.candidates:
            self.candidates.remove(player_id)
            logger.info(f"玩家 {player_id} 退出警长竞选")
            return True
        return False

    def cast_vote(self, voter_id: int, candidate_id: Optional[int]) -> bool:
        """
        投票

        Args:
            voter_id: 投票者ID
            candidate_id: 候选人ID（None表示弃票）

        Returns:
            是否投票成功
        """
        if candidate_id is not None and candidate_id not in self.candidates:
            logger.warning(f"无效的投票目标: {candidate_id}")
            return False

        self.votes[voter_id] = candidate_id
        logger.info(f"玩家 {voter_id} 投票给 {candidate_id if candidate_id else '弃票'}")
        return True

    def count_votes(self) -> SheriffVoteResult:
        """
        计票

        Returns:
            投票结果
        """
        vote_counts: Dict[int, int] = {c: 0 for c in self.candidates}

        for voter_id, candidate_id in self.votes.items():
            if candidate_id is not None and candidate_id in vote_counts:
                vote_counts[candidate_id] += 1

        result = SheriffVoteResult(vote_counts=vote_counts)

        if not vote_counts:
            return result

        # 找出最高票数
        max_votes = max(vote_counts.values())
        if max_votes == 0:
            return result

        # 找出得票最高的候选人
        top_candidates = [c for c, v in vote_counts.items() if v == max_votes]

        if len(top_candidates) == 1:
            result.elected_id = top_candidates[0]
        else:
            result.is_tie = True
            result.tie_candidates = top_candidates

        return result

    def elect_sheriff(
        self,
        player_id: int,
        players: List[Player],
    ) -> None:
        """
        选举警长

        Args:
            player_id: 当选玩家ID
            players: 所有玩家列表
        """
        self.sheriff_id = player_id
        self._is_election_done = True

        # 更新玩家状态
        for player in players:
            if player.player_id == player_id:
                player.become_sheriff()
                break

        # 记录历史
        self._election_history.append({
            "type": "election",
            "sheriff_id": player_id,
            "vote_counts": self.votes.copy(),
        })

        logger.info(f"玩家 {player_id} 当选警长")

    def transfer_badge(
        self,
        from_player_id: int,
        to_player_id: Optional[int],
        players: List[Player],
    ) -> bool:
        """
        移交警徽

        Args:
            from_player_id: 原警长ID
            to_player_id: 新警长ID（None表示撕毁警徽）
            players: 所有玩家列表

        Returns:
            是否移交成功
        """
        if self.sheriff_id != from_player_id:
            logger.warning(f"玩家 {from_player_id} 不是警长，无法移交警徽")
            return False

        # 撤销原警长身份
        for player in players:
            if player.player_id == from_player_id:
                player.lose_sheriff()
                break

        if to_player_id is not None:
            # 移交给新警长
            for player in players:
                if player.player_id == to_player_id:
                    if not player.is_alive:
                        logger.warning(f"目标玩家 {to_player_id} 已死亡，无法继承警徽")
                        to_player_id = None
                        break
                    player.become_sheriff()
                    self.sheriff_id = to_player_id
                    break

        if to_player_id is None:
            # 撕毁警徽
            self.sheriff_id = None

        # 记录历史
        self._election_history.append({
            "type": "transfer",
            "from_player": from_player_id,
            "to_player": to_player_id,
        })

        if to_player_id:
            logger.info(f"警徽从 {from_player_id} 号移交给 {to_player_id} 号")
        else:
            logger.info(f"{from_player_id} 号撕毁了警徽")

        return True

    def on_sheriff_death(
        self,
        players: List[Player],
    ) -> Optional[int]:
        """
        警长死亡时的处理

        Args:
            players: 所有玩家列表

        Returns:
            警长ID（如果需要处理移交）
        """
        if self.sheriff_id is not None:
            return self.sheriff_id
        return None

    def get_vote_weight(self, player_id: int) -> float:
        """
        获取玩家的投票权重

        Args:
            player_id: 玩家ID

        Returns:
            投票权重
        """
        if self.sheriff_id == player_id:
            return self.vote_weight
        return 1.0

    def skip_election(self) -> None:
        """跳过警长竞选（无人参选）"""
        self._is_election_done = True
        self.sheriff_id = None
        logger.info("无人参与警长竞选，跳过")

    def reset(self) -> None:
        """重置警长系统"""
        self.sheriff_id = None
        self.candidates = []
        self.votes = {}
        self._is_election_done = False
        self._election_history = []

    def get_candidate_info(self, players: List[Player]) -> List[Dict[str, Any]]:
        """
        获取候选人信息

        Args:
            players: 所有玩家列表

        Returns:
            候选人信息列表
        """
        result = []
        for player in players:
            if player.player_id in self.candidates and player.is_alive:
                result.append({
                    "player_id": player.player_id,
                    "name": player.name,
                    "votes": sum(1 for v in self.votes.values() if v == player.player_id),
                })
        return result

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典（用于存档）"""
        return {
            "vote_weight": self.vote_weight,
            "sheriff_id": self.sheriff_id,
            "candidates": self.candidates,
            "votes": self.votes,
            "is_election_done": self._is_election_done,
            "election_history": self._election_history,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SheriffSystem":
        """从字典创建"""
        system = cls(vote_weight=data.get("vote_weight", 1.5))
        system.sheriff_id = data.get("sheriff_id")
        system.candidates = data.get("candidates", [])
        system.votes = {int(k): v for k, v in data.get("votes", {}).items()}
        system._is_election_done = data.get("is_election_done", False)
        system._election_history = data.get("election_history", [])
        return system
