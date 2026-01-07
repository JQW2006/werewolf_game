"""
游戏状态机
管理游戏阶段的转换和流程控制
"""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Callable, Any, Set
from enum import Enum
import logging

from models.enums import GamePhase, GameState


logger = logging.getLogger(__name__)


@dataclass
class PhaseTransition:
    """阶段转换定义"""
    from_phase: GamePhase
    to_phase: GamePhase
    condition: Optional[Callable[["GameStateMachine"], bool]] = None
    priority: int = 0  # 优先级，数字越大优先级越高

    def can_transition(self, state_machine: "GameStateMachine") -> bool:
        """检查是否可以转换"""
        if self.condition is None:
            return True
        return self.condition(state_machine)


class GameStateMachine:
    """游戏状态机"""

    def __init__(self):
        self._current_phase: GamePhase = GamePhase.INIT
        self._game_state: GameState = GameState.NOT_STARTED
        self._round_number: int = 0
        self._is_first_day: bool = True
        self._phase_history: List[GamePhase] = []

        # 外部上下文，用于条件判断
        self._context: Dict[str, Any] = {}

        # 阶段转换回调
        self._on_enter_callbacks: Dict[GamePhase, List[Callable]] = {}
        self._on_exit_callbacks: Dict[GamePhase, List[Callable]] = {}

        # 初始化转换规则
        self._transitions: List[PhaseTransition] = []
        self._setup_transitions()

    @property
    def current_phase(self) -> GamePhase:
        """当前阶段"""
        return self._current_phase

    @property
    def game_state(self) -> GameState:
        """游戏状态"""
        return self._game_state

    @property
    def round_number(self) -> int:
        """当前回合数"""
        return self._round_number

    @property
    def is_first_day(self) -> bool:
        """是否是第一天"""
        return self._is_first_day

    @property
    def phase_history(self) -> List[GamePhase]:
        """阶段历史"""
        return self._phase_history.copy()

    @property
    def context(self) -> Dict[str, Any]:
        """获取上下文"""
        return self._context

    def set_context(self, key: str, value: Any) -> None:
        """设置上下文"""
        self._context[key] = value

    def get_context(self, key: str, default: Any = None) -> Any:
        """获取上下文值"""
        return self._context.get(key, default)

    def _setup_transitions(self) -> None:
        """设置阶段转换规则"""
        # 初始化 -> 设置
        self._add_transition(GamePhase.INIT, GamePhase.SETUP)

        # 设置 -> 角色选择
        self._add_transition(GamePhase.SETUP, GamePhase.ROLE_SELECT)

        # 角色选择 -> 角色分配
        self._add_transition(GamePhase.ROLE_SELECT, GamePhase.ROLE_ASSIGN)

        # 角色分配 -> 夜晚开始
        self._add_transition(GamePhase.ROLE_ASSIGN, GamePhase.NIGHT_START)

        # ===== 夜晚流程 =====
        # 夜晚开始 -> 守卫行动
        self._add_transition(GamePhase.NIGHT_START, GamePhase.GUARD_ACTION)

        # 守卫行动 -> 狼人行动
        self._add_transition(GamePhase.GUARD_ACTION, GamePhase.WOLF_ACTION)

        # 狼人行动 -> 女巫行动
        self._add_transition(GamePhase.WOLF_ACTION, GamePhase.WITCH_ACTION)

        # 女巫行动 -> 预言家行动
        self._add_transition(GamePhase.WITCH_ACTION, GamePhase.SEER_ACTION)

        # 预言家行动 -> 夜晚结束
        self._add_transition(GamePhase.SEER_ACTION, GamePhase.NIGHT_END)

        # 夜晚结束 -> 检查胜利（夜晚有人死亡时先检查是否游戏结束）
        self._add_transition(
            GamePhase.NIGHT_END,
            GamePhase.CHECK_WIN,
            condition=lambda sm: sm.get_context("night_has_deaths", False),
            priority=10,
        )

        # 夜晚结束 -> 白天开始（没有人死亡或检查胜利后继续）
        self._add_transition(
            GamePhase.NIGHT_END,
            GamePhase.DAY_START,
            condition=lambda sm: not sm.get_context("night_has_deaths", False),
        )

        # ===== 白天流程 =====
        # 白天开始 -> 死亡公告
        self._add_transition(GamePhase.DAY_START, GamePhase.DEATH_ANNOUNCE)

        # 死亡公告 -> 遗言（如果有人死亡）
        self._add_transition(
            GamePhase.DEATH_ANNOUNCE,
            GamePhase.LAST_WORDS,
            condition=lambda sm: sm.get_context("has_deaths", False),
        )

        # 死亡公告 -> 警长竞选（第一天且无人死亡）
        self._add_transition(
            GamePhase.DEATH_ANNOUNCE,
            GamePhase.SHERIFF_ELECT,
            condition=lambda sm: (
                sm.is_first_day
                and sm.get_context("enable_sheriff", True)
                and not sm.get_context("has_deaths", False)
            ),
        )

        # 死亡公告 -> 讨论（非第一天且无人死亡）
        self._add_transition(
            GamePhase.DEATH_ANNOUNCE,
            GamePhase.DISCUSSION,
            condition=lambda sm: (
                not sm.is_first_day
                and not sm.get_context("has_deaths", False)
            ),
        )

        # 遗言 -> 猎人开枪（如果猎人死亡且可以开枪）
        self._add_transition(
            GamePhase.LAST_WORDS,
            GamePhase.HUNTER_SHOT,
            condition=lambda sm: sm.get_context("hunter_can_shoot", False),
            priority=100,  # 最高优先级
        )

        # 遗言 -> 检查胜利（投票出局后的遗言，猎人不能开枪）
        self._add_transition(
            GamePhase.LAST_WORDS,
            GamePhase.CHECK_WIN,
            condition=lambda sm: (
                sm.get_context("last_words_from_vote", False)
                and not sm.get_context("hunter_can_shoot", False)
            ),
            priority=50,
        )

        # 遗言 -> 警长竞选（第一天，夜晚死亡后的遗言，猎人不能开枪，警长竞选未完成）
        self._add_transition(
            GamePhase.LAST_WORDS,
            GamePhase.SHERIFF_ELECT,
            condition=lambda sm: (
                sm.is_first_day
                and sm.get_context("enable_sheriff", True)
                and not sm.get_context("hunter_can_shoot", False)
                and not sm.get_context("last_words_from_vote", False)
                and not sm.get_context("sheriff_election_done", False)
            ),
            priority=40,
        )

        # 遗言 -> 讨论（非第一天，夜晚死亡后的遗言，猎人不能开枪）
        self._add_transition(
            GamePhase.LAST_WORDS,
            GamePhase.DISCUSSION,
            condition=lambda sm: (
                not sm.is_first_day
                and not sm.get_context("hunter_can_shoot", False)
                and not sm.get_context("last_words_from_vote", False)
            ),
            priority=30,
        )

        # 遗言 -> 讨论（第一天，夜晚死亡后的遗言，但警长竞选已完成或不启用）
        self._add_transition(
            GamePhase.LAST_WORDS,
            GamePhase.DISCUSSION,
            condition=lambda sm: (
                sm.is_first_day
                and not sm.get_context("hunter_can_shoot", False)
                and not sm.get_context("last_words_from_vote", False)
                and (not sm.get_context("enable_sheriff", True) or sm.get_context("sheriff_election_done", False))
            ),
            priority=25,
        )

        # 猎人开枪 -> 检查胜利（检查是否有一方已经获胜）
        self._add_transition(
            GamePhase.HUNTER_SHOT,
            GamePhase.CHECK_WIN,
            priority=10,  # 最高优先级，先检查胜利条件
        )

        # 如果游戏未结束，CHECK_WIN 会根据条件继续流程

        # 警长竞选 -> 警长竞选发言
        self._add_transition(GamePhase.SHERIFF_ELECT, GamePhase.SHERIFF_SPEECH)

        # 警长竞选发言 -> 警长投票
        self._add_transition(GamePhase.SHERIFF_SPEECH, GamePhase.SHERIFF_VOTE)

        # 警长投票 -> 讨论
        self._add_transition(GamePhase.SHERIFF_VOTE, GamePhase.DISCUSSION)

        # 讨论 -> 投票
        self._add_transition(GamePhase.DISCUSSION, GamePhase.VOTE)

        # 投票 -> 投票结果
        self._add_transition(GamePhase.VOTE, GamePhase.VOTE_RESULT)

        # 投票结果 -> 遗言（有人被投票出局）
        self._add_transition(
            GamePhase.VOTE_RESULT,
            GamePhase.LAST_WORDS,
            condition=lambda sm: sm.get_context("vote_has_execution", False),
        )

        # 投票结果 -> 检查胜利（无人被投票出局）
        self._add_transition(
            GamePhase.VOTE_RESULT,
            GamePhase.CHECK_WIN,
            condition=lambda sm: not sm.get_context("vote_has_execution", False),
        )

        # 检查胜利 -> 游戏结束（有一方获胜）
        self._add_transition(
            GamePhase.CHECK_WIN,
            GamePhase.GAME_END,
            condition=lambda sm: sm.get_context("game_over", False),
            priority=100,  # 最高优先级
        )

        # 检查胜利 -> 白天开始（游戏继续，从夜晚结束直接进入检查）
        self._add_transition(
            GamePhase.CHECK_WIN,
            GamePhase.DAY_START,
            condition=lambda sm: (
                not sm.get_context("game_over", False)
                and sm.get_context("check_win_from_night_end", False)
            ),
            priority=60,
        )

        # 检查胜利 -> 警长竞选（第一天，游戏继续，从夜晚死亡进入，警长竞选未完成）
        self._add_transition(
            GamePhase.CHECK_WIN,
            GamePhase.SHERIFF_ELECT,
            condition=lambda sm: (
                not sm.get_context("game_over", False)
                and sm.is_first_day
                and sm.get_context("enable_sheriff", True)
                and sm.get_context("check_win_from_death", False)
                and not sm.get_context("last_words_from_vote", False)  # 排除投票处决
                and not sm.get_context("sheriff_election_done", False)
            ),
            priority=50,
        )

        # 检查胜利 -> 讨论（游戏继续，从夜晚死亡进入，非第一天或警长竞选已完成）
        self._add_transition(
            GamePhase.CHECK_WIN,
            GamePhase.DISCUSSION,
            condition=lambda sm: (
                not sm.get_context("game_over", False)
                and sm.get_context("check_win_from_death", False)
                and not sm.get_context("last_words_from_vote", False)  # 排除投票处决
                and (not sm.is_first_day or not sm.get_context("enable_sheriff", True) or sm.get_context("sheriff_election_done", False))
            ),
            priority=40,
        )

        # 检查胜利 -> 夜晚开始（游戏继续，从投票处决或投票结果进入）
        self._add_transition(
            GamePhase.CHECK_WIN,
            GamePhase.NIGHT_START,
            condition=lambda sm: (
                not sm.get_context("game_over", False)
                and (not sm.get_context("check_win_from_death", False) or sm.get_context("last_words_from_vote", False))
            ),
            priority=30,
        )

        # 游戏结束 -> 复盘
        self._add_transition(GamePhase.GAME_END, GamePhase.REPLAY)

    def _add_transition(
        self,
        from_phase: GamePhase,
        to_phase: GamePhase,
        condition: Optional[Callable[["GameStateMachine"], bool]] = None,
        priority: int = 0,
    ) -> None:
        """添加转换规则"""
        self._transitions.append(
            PhaseTransition(from_phase, to_phase, condition, priority)
        )

    def get_possible_transitions(self) -> List[GamePhase]:
        """获取当前阶段可能的转换目标"""
        possible = []
        for t in self._transitions:
            if t.from_phase == self._current_phase and t.can_transition(self):
                possible.append(t.to_phase)
        return possible

    def get_next_phase(self) -> Optional[GamePhase]:
        """获取下一个阶段"""
        valid_transitions = [
            t for t in self._transitions
            if t.from_phase == self._current_phase and t.can_transition(self)
        ]

        if not valid_transitions:
            return None

        # 按优先级排序，取最高优先级
        valid_transitions.sort(key=lambda t: t.priority, reverse=True)
        return valid_transitions[0].to_phase

    def transition_to(self, target_phase: GamePhase) -> bool:
        """
        转换到指定阶段

        Args:
            target_phase: 目标阶段

        Returns:
            是否转换成功
        """
        # 检查是否可以转换
        valid_transitions = [
            t for t in self._transitions
            if t.from_phase == self._current_phase
            and t.to_phase == target_phase
            and t.can_transition(self)
        ]

        if not valid_transitions:
            logger.warning(
                f"无法从 {self._current_phase.name} 转换到 {target_phase.name}"
            )
            return False

        # 执行退出回调
        self._execute_exit_callbacks()

        # 记录历史
        self._phase_history.append(self._current_phase)

        # 更新阶段
        old_phase = self._current_phase
        self._current_phase = target_phase

        # 更新回合数和首日标记
        if target_phase == GamePhase.NIGHT_START:
            self._round_number += 1
            if self._round_number > 1:
                self._is_first_day = False

        # 更新游戏状态
        if target_phase == GamePhase.GAME_END:
            self._game_state = GameState.FINISHED
        elif target_phase in [GamePhase.INIT, GamePhase.SETUP]:
            self._game_state = GameState.NOT_STARTED
        else:
            self._game_state = GameState.RUNNING

        # 执行进入回调
        self._execute_enter_callbacks()

        logger.info(f"阶段转换: {old_phase.name} -> {target_phase.name}")
        return True

    def advance(self) -> bool:
        """
        自动前进到下一个阶段

        Returns:
            是否成功前进
        """
        next_phase = self.get_next_phase()
        if next_phase is None:
            logger.warning(f"无法从 {self._current_phase.name} 前进")
            return False
        return self.transition_to(next_phase)

    def force_transition(self, target_phase: GamePhase) -> None:
        """
        强制转换到指定阶段（跳过条件检查）
        仅用于特殊情况，如加载存档
        """
        self._phase_history.append(self._current_phase)
        self._current_phase = target_phase
        logger.warning(f"强制转换到 {target_phase.name}")

    def register_on_enter(
        self, phase: GamePhase, callback: Callable[[], None]
    ) -> None:
        """注册进入阶段的回调"""
        if phase not in self._on_enter_callbacks:
            self._on_enter_callbacks[phase] = []
        self._on_enter_callbacks[phase].append(callback)

    def register_on_exit(
        self, phase: GamePhase, callback: Callable[[], None]
    ) -> None:
        """注册退出阶段的回调"""
        if phase not in self._on_exit_callbacks:
            self._on_exit_callbacks[phase] = []
        self._on_exit_callbacks[phase].append(callback)

    def _execute_enter_callbacks(self) -> None:
        """执行进入回调"""
        callbacks = self._on_enter_callbacks.get(self._current_phase, [])
        for callback in callbacks:
            try:
                callback()
            except Exception as e:
                logger.error(f"进入回调执行失败: {e}")

    def _execute_exit_callbacks(self) -> None:
        """执行退出回调"""
        callbacks = self._on_exit_callbacks.get(self._current_phase, [])
        for callback in callbacks:
            try:
                callback()
            except Exception as e:
                logger.error(f"退出回调执行失败: {e}")

    def reset(self) -> None:
        """重置状态机"""
        self._current_phase = GamePhase.INIT
        self._game_state = GameState.NOT_STARTED
        self._round_number = 0
        self._is_first_day = True
        self._phase_history.clear()
        self._context.clear()

    def pause(self) -> None:
        """暂停游戏"""
        if self._game_state == GameState.RUNNING:
            self._game_state = GameState.PAUSED

    def resume(self) -> None:
        """恢复游戏"""
        if self._game_state == GameState.PAUSED:
            self._game_state = GameState.RUNNING

    def is_night_phase(self) -> bool:
        """是否是夜晚阶段"""
        night_phases = {
            GamePhase.NIGHT_START,
            GamePhase.GUARD_ACTION,
            GamePhase.WOLF_ACTION,
            GamePhase.WITCH_ACTION,
            GamePhase.SEER_ACTION,
            GamePhase.NIGHT_END,
        }
        return self._current_phase in night_phases

    def is_day_phase(self) -> bool:
        """是否是白天阶段"""
        day_phases = {
            GamePhase.DAY_START,
            GamePhase.DEATH_ANNOUNCE,
            GamePhase.LAST_WORDS,
            GamePhase.HUNTER_SHOT,
            GamePhase.SHERIFF_ELECT,
            GamePhase.SHERIFF_SPEECH,
            GamePhase.SHERIFF_VOTE,
            GamePhase.DISCUSSION,
            GamePhase.VOTE,
            GamePhase.VOTE_RESULT,
        }
        return self._current_phase in day_phases

    def get_phase_display_name(self) -> str:
        """获取当前阶段的显示名称"""
        phase_names = {
            GamePhase.INIT: "初始化",
            GamePhase.SETUP: "游戏设置",
            GamePhase.ROLE_SELECT: "角色选择",
            GamePhase.ROLE_ASSIGN: "角色分配",
            GamePhase.NIGHT_START: f"第 {self._round_number} 夜",
            GamePhase.GUARD_ACTION: "守卫行动",
            GamePhase.WOLF_ACTION: "狼人行动",
            GamePhase.WITCH_ACTION: "女巫行动",
            GamePhase.SEER_ACTION: "预言家行动",
            GamePhase.NIGHT_END: "天亮了",
            GamePhase.DAY_START: f"第 {self._round_number} 天",
            GamePhase.DEATH_ANNOUNCE: "死亡公告",
            GamePhase.LAST_WORDS: "遗言环节",
            GamePhase.HUNTER_SHOT: "猎人开枪",
            GamePhase.SHERIFF_ELECT: "警长竞选",
            GamePhase.SHERIFF_SPEECH: "竞选发言",
            GamePhase.SHERIFF_VOTE: "警长投票",
            GamePhase.DISCUSSION: "自由讨论",
            GamePhase.VOTE: "投票环节",
            GamePhase.VOTE_RESULT: "投票结果",
            GamePhase.CHECK_WIN: "检查胜负",
            GamePhase.GAME_END: "游戏结束",
            GamePhase.REPLAY: "游戏复盘",
        }
        return phase_names.get(self._current_phase, self._current_phase.name)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典（用于存档）"""
        return {
            "current_phase": self._current_phase.name,
            "game_state": self._game_state.name,
            "round_number": self._round_number,
            "is_first_day": self._is_first_day,
            "phase_history": [p.name for p in self._phase_history],
            "context": self._context.copy(),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "GameStateMachine":
        """从字典恢复状态机"""
        sm = cls()
        sm._current_phase = GamePhase[data["current_phase"]]
        sm._game_state = GameState[data["game_state"]]
        sm._round_number = data["round_number"]
        sm._is_first_day = data["is_first_day"]
        sm._phase_history = [GamePhase[p] for p in data.get("phase_history", [])]
        sm._context = data.get("context", {})
        return sm

    def __repr__(self) -> str:
        return (
            f"GameStateMachine(phase={self._current_phase.name}, "
            f"round={self._round_number}, state={self._game_state.name})"
        )
