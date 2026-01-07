"""
阶段管理器
负责执行各个游戏阶段的具体逻辑
"""
from __future__ import annotations
from typing import TYPE_CHECKING, Dict, List, Optional, Any, Callable
from dataclasses import dataclass, field
import asyncio
import logging
import random

from models.enums import (
    GamePhase,
    RoleType,
    DeathReason,
    ActionType,
    Faction,
    WinCondition,
)

if TYPE_CHECKING:
    from models.player import Player
    from core.state_machine import GameStateMachine
    from core.game_record import GameRecord
    from core.sheriff_system import SheriffSystem
    from ai.ai_player import AIPlayerManager
    from human.human_player import HumanPlayer
    from ui.terminal_ui import TerminalUI

logger = logging.getLogger(__name__)


@dataclass
class NightResult:
    """夜晚结果"""
    wolf_target: Optional[int] = None
    guard_target: Optional[int] = None
    witch_save: bool = False
    witch_poison_target: Optional[int] = None
    seer_target: Optional[int] = None
    seer_result: Optional[str] = None

    deaths: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class VoteResult:
    """投票结果"""
    vote_counts: Dict[int, float] = field(default_factory=dict)
    executed_id: Optional[int] = None
    is_tie: bool = False


class PhaseManager:
    """
    阶段管理器

    负责执行各个游戏阶段的具体逻辑：
    - 夜晚行动处理
    - 白天讨论和投票
    - 警长竞选
    - 胜负判定
    """

    def __init__(
        self,
        players: List[Player],
        state_machine: GameStateMachine,
        ui: TerminalUI,
        game_record: GameRecord,
        sheriff_system: SheriffSystem,
        ai_manager: AIPlayerManager,
        human_player: Optional[HumanPlayer] = None,
    ):
        self.players = players
        self.state_machine = state_machine
        self.ui = ui
        self.game_record = game_record
        self.sheriff_system = sheriff_system
        self.ai_manager = ai_manager
        self.human_player = human_player

        # 夜晚结果
        self._night_result = NightResult()

        # 角色缓存
        self._wolves: List[int] = []
        self._seer_id: Optional[int] = None
        self._witch_id: Optional[int] = None
        self._guard_id: Optional[int] = None
        self._hunter_id: Optional[int] = None
        self._human_player_id: Optional[int] = None

    def set_human_player_id(self, player_id: int) -> None:
        """设置人类玩家ID"""
        self._human_player_id = player_id

    def cache_roles(self) -> None:
        """缓存角色信息"""
        self._wolves = []
        self._seer_id = None
        self._witch_id = None
        self._guard_id = None
        self._hunter_id = None

        for player in self.players:
            if player.role_type == RoleType.WEREWOLF:
                self._wolves.append(player.player_id)
            elif player.role_type == RoleType.SEER:
                self._seer_id = player.player_id
            elif player.role_type == RoleType.WITCH:
                self._witch_id = player.player_id
            elif player.role_type == RoleType.GUARD:
                self._guard_id = player.player_id
            elif player.role_type == RoleType.HUNTER:
                self._hunter_id = player.player_id

    def get_player(self, player_id: int) -> Optional[Player]:
        """获取玩家"""
        for player in self.players:
            if player.player_id == player_id:
                return player
        return None

    def get_alive_players(self) -> List[Player]:
        """获取存活玩家"""
        return [p for p in self.players if p.is_alive]

    def get_alive_player_ids(self) -> List[int]:
        """获取存活玩家ID"""
        return [p.player_id for p in self.players if p.is_alive]

    # ========== 夜晚阶段 ==========

    async def execute_night_start(self) -> None:
        """执行夜晚开始"""
        round_number = self.state_machine.round_number
        self._night_result = NightResult()

        # 重置玩家夜晚状态
        for player in self.players:
            player.reset_night_status()

        # 重置状态标记
        self.state_machine.set_context("check_win_from_death", False)
        self.state_machine.set_context("last_words_from_vote", False)

        self.ui.show_night_start(round_number)
        self.game_record.start_round(round_number)
        await asyncio.sleep(1)

    async def execute_guard_action(self) -> None:
        """执行守卫行动"""
        guard = self.get_player(self._guard_id) if self._guard_id else None
        if not guard or not guard.is_alive:
            # 守卫已死亡，不显示任何信息，直接跳过
            return

        round_number = self.state_machine.round_number
        self.ui.show_phase_banner("守卫行动", "守卫正在选择守护目标...")

        # 获取可守护目标（不能连续守同一人）
        last_protected = guard.role.last_protected_id if hasattr(guard.role, 'last_protected_id') else None
        targets = [
            {"id": p.player_id, "name": p.name}
            for p in self.get_alive_players()
            if p.player_id != last_protected
        ]

        if guard.player_id == self._human_player_id:
            # 人类玩家操作
            self.ui.show_guard_info(last_protected, self.get_player(last_protected).name if last_protected else "")
            action = await self.human_player.night_action(
                GamePhase.GUARD_ACTION,
                self.players,
                {"last_protected_id": last_protected},
            )
            target_id = action.target_id if action else None
        else:
            # AI决策
            ai_player = self.ai_manager.get_ai_player(guard.player_id)
            if ai_player:
                decision = await ai_player.make_decision("guard_protect", targets, {"last_protected": last_protected})
                target_id = decision.target_id
                ai_player.update_after_guard_action(target_id)
            else:
                target_id = random.choice([t["id"] for t in targets]) if targets else None

        # 执行守护
        if target_id:
            target_player = self.get_player(target_id)
            if target_player:
                target_player.is_protected = True
                if hasattr(guard.role, 'last_protected_id'):
                    guard.role.last_protected_id = target_id

        self._night_result.guard_target = target_id
        self.game_record.record_guard_protect(round_number, guard.player_id, target_id)

    async def execute_wolf_action(self) -> None:
        """执行狼人行动"""
        alive_wolves = [w for w in self._wolves if self.get_player(w) and self.get_player(w).is_alive]
        if not alive_wolves:
            return

        round_number = self.state_machine.round_number
        self.ui.show_phase_banner("狼人行动", "狼人正在选择击杀目标...")

        # 获取可杀目标（包括狼人自己，允许自刀）
        targets = [
            {"id": p.player_id, "name": p.name}
            for p in self.get_alive_players()
        ]

        # 检查是否有人类狼人
        human_is_wolf = self._human_player_id in alive_wolves

        if human_is_wolf:
            # 人类狼人操作
            teammates = [{"player_id": w, "name": self.get_player(w).name} for w in alive_wolves if w != self._human_player_id]
            self.ui.show_wolf_info(teammates)

            # 先显示AI狼人队友的建议
            if len(alive_wolves) > 1:
                await self._wolf_discussion(alive_wolves, targets, human_is_wolf=True)

            action = await self.human_player.night_action(
                GamePhase.WOLF_ACTION,
                self.players,
                {"wolf_teammates": alive_wolves},
            )
            target_id = action.target_id if action else None
        else:
            # AI狼人讨论决策
            target_id = await self._wolf_discussion(alive_wolves, targets, human_is_wolf=False)

        # 标记目标
        if target_id:
            target_player = self.get_player(target_id)
            if target_player:
                target_player.is_targeted_by_wolf = True

        self._night_result.wolf_target = target_id
        self.game_record.record_wolf_kill(round_number, alive_wolves, target_id)

    async def _wolf_discussion(
        self,
        alive_wolves: List[int],
        targets: List[Dict[str, Any]],
        human_is_wolf: bool = False
    ) -> Optional[int]:
        """
        狼人内部讨论

        Args:
            alive_wolves: 存活狼人ID列表
            targets: 可选目标列表
            human_is_wolf: 是否有人类狼人参与

        Returns:
            如果human_is_wolf为True，返回None（人类自行选择）
            否则返回AI狼人商议后的目标ID
        """
        # 收集每个AI狼人的建议
        suggestions = []

        for wolf_id in alive_wolves:
            if wolf_id == self._human_player_id:
                continue

            ai_player = self.ai_manager.get_ai_player(wolf_id)
            if not ai_player:
                continue

            # 获取狼人的击杀建议
            decision = await ai_player.make_decision(
                "wolf_suggest",
                targets,
                {"teammates": alive_wolves, "is_discussion": True}
            )

            wolf_player = self.get_player(wolf_id)
            target_player = self.get_player(decision.target_id) if decision.target_id else None

            suggestion = {
                "wolf_id": wolf_id,
                "wolf_name": wolf_player.name if wolf_player else f"玩家{wolf_id}",
                "target_id": decision.target_id,
                "target_name": target_player.name if target_player else "无",
                "reason": decision.reason if hasattr(decision, 'reason') and decision.reason else "这是我的建议"
            }
            suggestions.append(suggestion)

            # 显示狼人讨论内容
            if human_is_wolf:
                self.ui.show_wolf_suggestion(
                    wolf_id,
                    suggestion["wolf_name"],
                    suggestion["target_id"],
                    suggestion["target_name"],
                    suggestion["reason"]
                )

        if human_is_wolf:
            # 人类狼人自行决定，返回None
            return None

        # AI狼人投票决定最终目标
        if not suggestions:
            return random.choice([t["id"] for t in targets]) if targets else None

        # 统计投票
        vote_counts = {}
        for s in suggestions:
            tid = s["target_id"]
            if tid:
                vote_counts[tid] = vote_counts.get(tid, 0) + 1

        if not vote_counts:
            return random.choice([t["id"] for t in targets]) if targets else None

        # 选择票数最多的目标
        max_votes = max(vote_counts.values())
        top_targets = [tid for tid, votes in vote_counts.items() if votes == max_votes]

        return random.choice(top_targets)

    async def execute_witch_action(self) -> None:
        """执行女巫行动"""
        witch = self.get_player(self._witch_id) if self._witch_id else None
        if not witch or not witch.is_alive:
            # 女巫已死亡，不显示任何信息，直接跳过
            return

        round_number = self.state_machine.round_number
        self.ui.show_phase_banner("女巫行动", "女巫正在选择使用药水...")

        # 获取女巫状态
        has_save = getattr(witch.role, 'has_save_potion', True)
        has_poison = getattr(witch.role, 'has_poison_potion', True)
        wolf_target = self._night_result.wolf_target

        # 检查是否自己被杀
        is_self_killed = wolf_target == witch.player_id
        can_self_save = self.state_machine.round_number == 1  # 只有第一晚可以自救

        if witch.player_id == self._human_player_id:
            # 人类玩家操作
            killed_name = self.get_player(wolf_target).name if wolf_target else ""
            self.ui.show_witch_info(wolf_target, killed_name, has_save, has_poison)

            action = await self.human_player.night_action(
                GamePhase.WITCH_ACTION,
                self.players,
                {
                    "has_save_potion": has_save,
                    "has_poison_potion": has_poison,
                    "killed_player_id": wolf_target,
                    "can_self_save": can_self_save,
                },
            )

            if action:
                data = action.data
                if data.get("save_target"):
                    self._night_result.witch_save = True
                    witch.role.has_save_potion = False
                elif data.get("poison_target"):
                    self._night_result.witch_poison_target = data["poison_target"]
                    witch.role.has_poison_potion = False
        else:
            # AI决策
            ai_player = self.ai_manager.get_ai_player(witch.player_id)
            if ai_player:
                # 决定是否救人
                if has_save and wolf_target:
                    save_context = {
                        "killed_id": wolf_target,
                        "is_self": is_self_killed,
                        "can_self_save": can_self_save,
                    }
                    save_decision = await ai_player.make_decision(
                        "witch_save",
                        [{"id": 1, "name": "救"}, {"id": 0, "name": "不救"}],
                        save_context,
                    )
                    if save_decision.target_id == 1:
                        self._night_result.witch_save = True
                        ai_player.update_after_witch_action(True, False)

                # 决定是否毒人
                if has_poison and not self._night_result.witch_save:
                    poison_targets = [
                        {"id": p.player_id, "name": p.name}
                        for p in self.get_alive_players()
                        if p.player_id != witch.player_id
                    ]
                    poison_decision = await ai_player.make_decision("witch_poison", poison_targets)
                    if poison_decision.target_id:
                        self._night_result.witch_poison_target = poison_decision.target_id
                        ai_player.update_after_witch_action(False, True)

        # 记录
        self.game_record.record_witch_save(round_number, witch.player_id, wolf_target, self._night_result.witch_save)
        self.game_record.record_witch_poison(round_number, witch.player_id, self._night_result.witch_poison_target, self._night_result.witch_poison_target is not None)

    async def execute_seer_action(self) -> None:
        """执行预言家行动"""
        seer = self.get_player(self._seer_id) if self._seer_id else None
        if not seer or not seer.is_alive:
            # 预言家已死亡，不显示任何信息，直接跳过
            return

        round_number = self.state_machine.round_number
        self.ui.show_phase_banner("预言家行动", "预言家正在选择查验目标...")

        # 获取可查验目标
        targets = [
            {"id": p.player_id, "name": p.name}
            for p in self.get_alive_players()
            if p.player_id != seer.player_id
        ]

        if seer.player_id == self._human_player_id:
            # 人类玩家操作
            action = await self.human_player.night_action(GamePhase.SEER_ACTION, self.players)
            target_id = action.target_id if action else None
        else:
            # AI决策
            ai_player = self.ai_manager.get_ai_player(seer.player_id)
            if ai_player:
                decision = await ai_player.make_decision("seer_check", targets)
                target_id = decision.target_id
            else:
                target_id = random.choice([t["id"] for t in targets]) if targets else None

        # 执行查验
        if target_id:
            target_player = self.get_player(target_id)
            if target_player:
                is_werewolf = target_player.is_werewolf
                result_display = "狼人" if is_werewolf else "好人"
                result_code = "werewolf" if is_werewolf else "villager"  # 用于记忆系统
                self._night_result.seer_target = target_id
                self._night_result.seer_result = result_display

                # 显示结果给玩家
                if seer.player_id == self._human_player_id:
                    self.ui.show_seer_result(target_id, target_player.name, is_werewolf)
                    await asyncio.sleep(2)
                else:
                    ai_player = self.ai_manager.get_ai_player(seer.player_id)
                    if ai_player:
                        ai_player.update_after_seer_check(target_id, result_code)

                self.game_record.record_seer_check(round_number, seer.player_id, target_id, result_display)

    async def execute_night_end(self) -> None:
        """执行夜晚结束，计算死亡"""
        round_number = self.state_machine.round_number

        # 计算死亡
        deaths = []

        # 狼人击杀
        if self._night_result.wolf_target:
            target = self.get_player(self._night_result.wolf_target)
            if target:
                # 检查是否被守护
                if target.is_protected:
                    logger.info(f"{target.player_id}号被守卫守护，免受狼人袭击")
                # 检查是否被女巫救
                elif self._night_result.witch_save:
                    logger.info(f"{target.player_id}号被女巫救了")
                else:
                    target.kill(DeathReason.WOLF_KILL, round_number)
                    deaths.append({
                        "player_id": target.player_id,
                        "name": target.name,
                        "reason": DeathReason.WOLF_KILL.value,
                    })

        # 女巫毒杀
        if self._night_result.witch_poison_target:
            target = self.get_player(self._night_result.witch_poison_target)
            if target and target.is_alive:
                target.kill(DeathReason.WITCH_POISON, round_number)
                deaths.append({
                    "player_id": target.player_id,
                    "name": target.name,
                    "reason": DeathReason.WITCH_POISON.value,
                })

        self._night_result.deaths = deaths

        # 设置状态机上下文
        self.state_machine.set_context("has_deaths", len(deaths) > 0)
        self.state_machine.set_context("night_deaths", deaths)
        # 标记夜晚是否有死亡，用于决定是否从夜晚结束直接进入胜利检查
        self.state_machine.set_context("night_has_deaths", len(deaths) > 0)
        # 如果有死亡，标记是从夜晚结束进入检查胜利
        if len(deaths) > 0:
            self.state_machine.set_context("check_win_from_night_end", True)
        else:
            self.state_machine.set_context("check_win_from_night_end", False)

    # ========== 白天阶段 ==========

    async def execute_day_start(self) -> None:
        """执行白天开始"""
        round_number = self.state_machine.round_number
        # 清除夜晚结束进入检查胜利的标志
        self.state_machine.set_context("check_win_from_night_end", False)
        self.ui.show_day_start(round_number)
        await asyncio.sleep(1)

    async def execute_death_announce(self) -> None:
        """执行死亡公告"""
        round_number = self.state_machine.round_number
        deaths = self._night_result.deaths

        if deaths:
            self.ui.show_death_announce(deaths)
            self.game_record.record_death_announce(round_number, deaths)

            # 广播死亡事件给所有AI玩家
            for death in deaths:
                player_id = death["player_id"]
                reason = death["reason"]
                self.ai_manager.broadcast_death(player_id, reason, "DEATH_ANNOUNCE")

            # 检查是否有猎人死亡且可以开枪
            for death in deaths:
                player_id = death["player_id"]
                player = self.get_player(player_id)
                if player and player.role_type == RoleType.HUNTER:
                    reason = DeathReason(death["reason"])
                    if reason.can_hunter_shoot:
                        self.state_machine.set_context("hunter_can_shoot", True)
                        self.state_machine.set_context("hunter_id", player_id)
                        break
        else:
            self.ui.system_message("昨晚是平安夜，没有人死亡")

        await asyncio.sleep(2)

    async def execute_last_words(self) -> None:
        """执行遗言环节"""
        round_number = self.state_machine.round_number
        deaths = self._night_result.deaths

        for death in deaths:
            player_id = death["player_id"]
            player = self.get_player(player_id)
            if not player:
                continue

            self.ui.show_phase_banner("遗言环节", f"{player.display_name} 正在发表遗言...")

            # 如果是警长，先处理警徽移交
            if player.is_sheriff:
                await self._handle_sheriff_transfer(player)

            # 发表遗言
            if player.player_id == self._human_player_id:
                content = await self.human_player.last_words()
            else:
                ai_player = self.ai_manager.get_ai_player(player.player_id)
                if ai_player:
                    content = await ai_player.generate_speech("LAST_WORDS")
                else:
                    content = "希望好人能赢..."

            await self.ui.show_speech(player.player_id, player.name, content)

            # 广播遗言给所有AI玩家
            self.ai_manager.broadcast_speech(player.player_id, content, "LAST_WORDS")

            self.game_record.record_last_words(round_number, player.player_id, content)
            self.game_record.record_player_death(round_number, player.player_id, death["reason"], "LAST_WORDS")

        # 如果没有猎人开枪，标记这次检查胜利是从死亡事件进入的
        if not self.state_machine.get_context("hunter_can_shoot", False):
            self.state_machine.set_context("check_win_from_death", True)

    async def _handle_sheriff_transfer(self, player: Player) -> None:
        """处理警徽移交"""
        round_number = self.state_machine.round_number
        alive_players = [p for p in self.get_alive_players() if p.player_id != player.player_id]

        if player.player_id == self._human_player_id:
            target_id = await self.human_player.transfer_sheriff_badge(alive_players)
        else:
            # AI决策移交目标
            ai_player = self.ai_manager.get_ai_player(player.player_id)
            if ai_player:
                targets = [{"id": p.player_id, "name": p.name} for p in alive_players]
                decision = await ai_player.make_decision("sheriff_transfer", targets)
                target_id = decision.target_id
            else:
                target_id = random.choice([p.player_id for p in alive_players]) if alive_players else None

        self.sheriff_system.transfer_badge(player.player_id, target_id, self.players)
        self.game_record.record_sheriff_transfer(round_number, player.player_id, target_id)

        if target_id:
            target = self.get_player(target_id)
            self.ui.system_message(f"{player.display_name} 将警徽移交给了 {target.display_name}")
        else:
            self.ui.system_message(f"{player.display_name} 撕毁了警徽")

    async def execute_hunter_shot(self) -> None:
        """执行猎人开枪"""
        hunter_id = self.state_machine.get_context("hunter_id")
        if not hunter_id:
            return

        hunter = self.get_player(hunter_id)
        if not hunter:
            return

        round_number = self.state_machine.round_number
        self.ui.show_phase_banner("猎人开枪", f"猎人 {hunter.display_name} 可以选择带走一人！")

        alive_players = [p for p in self.get_alive_players() if p.player_id != hunter_id]

        if hunter.player_id == self._human_player_id:
            target_id = await self.human_player.hunter_shot(self.players, hunter.death_reason)
        else:
            # AI决策
            ai_player = self.ai_manager.get_ai_player(hunter.player_id)
            if ai_player:
                targets = [{"id": p.player_id, "name": p.name} for p in alive_players]
                decision = await ai_player.make_decision("hunter_shoot", targets)
                target_id = decision.target_id
            else:
                target_id = None

        if target_id:
            target = self.get_player(target_id)
            if target:
                target.kill(DeathReason.HUNTER_SHOT, round_number)
                self.ui.system_message(f"猎人开枪带走了 {target.display_name}！")

                # 广播死亡事件给所有AI玩家
                self.ai_manager.broadcast_death(target_id, DeathReason.HUNTER_SHOT.value, "HUNTER_SHOT")

                self.game_record.record_hunter_shot(round_number, hunter_id, target_id, "HUNTER_SHOT")
                self.game_record.record_player_death(round_number, target_id, DeathReason.HUNTER_SHOT.value, "HUNTER_SHOT")

        # 清除上下文
        self.state_machine.set_context("hunter_can_shoot", False)
        self.state_machine.set_context("hunter_id", None)
        # 标记这次检查胜利是从死亡事件进入的
        self.state_machine.set_context("check_win_from_death", True)

    async def execute_sheriff_elect(self) -> None:
        """执行警长竞选"""
        round_number = self.state_machine.round_number
        self.ui.show_phase_banner("警长竞选", "开始警长竞选...")

        self.sheriff_system.start_election()
        alive_players = self.get_alive_players()

        self.ui.system_message("正在收集竞选意向...")

        self.ui.system_message("AI玩家正在思考中...")

        # 先并行获取所有AI玩家的竞选意向
        ai_decisions = {}
        ai_tasks = []
        for player in alive_players:
            if player.player_id != self._human_player_id:
                ai_player = self.ai_manager.get_ai_player(player.player_id)
                if ai_player:
                    task = ai_player.make_decision(
                        "sheriff_run",
                        [{"id": 1, "name": "参选"}, {"id": 0, "name": "不参选"}],
                    )
                    ai_tasks.append((player.player_id, task))

        # 并行执行所有AI决策
        if ai_tasks:
            results = await asyncio.gather(*[t[1] for t in ai_tasks], return_exceptions=True)
            for i, (player_id, _) in enumerate(ai_tasks):
                if not isinstance(results[i], Exception):
                    ai_decisions[player_id] = results[i].target_id == 1
                else:
                    ai_decisions[player_id] = False

        # 按编号顺序显示结果和处理人类玩家
        for player in alive_players:
            if player.player_id == self._human_player_id:
                if await self.human_player.sheriff_election_decision():
                    self.sheriff_system.register_candidate(player.player_id)
                    self.ui.system_message(f"{player.display_name} 参与竞选")
                else:
                    self.ui.system_message(f"{player.display_name} 不参与竞选")
            else:
                if ai_decisions.get(player.player_id, False):
                    self.sheriff_system.register_candidate(player.player_id)
                    self.ui.system_message(f"{player.display_name} 参与竞选")
                else:
                    self.ui.system_message(f"{player.display_name} 不参与竞选")

        if not self.sheriff_system.candidates:
            self.sheriff_system.skip_election()
            self.ui.system_message("无人参与竞选，跳过警长选举")
            # 标记警长竞选已完成
            self.state_machine.set_context("sheriff_election_done", True)
            return

        self.game_record.record_sheriff_campaign(round_number, self.sheriff_system.candidates)

    async def execute_sheriff_speech(self) -> None:
        """执行警长竞选发言"""
        round_number = self.state_machine.round_number
        candidates = self.sheriff_system.candidates

        self.ui.show_phase_banner("竞选发言", "候选人依次发表竞选演说...")

        for candidate_id in candidates:
            player = self.get_player(candidate_id)
            if not player:
                continue

            if player.player_id == self._human_player_id:
                content = await self.human_player.sheriff_speech()
            else:
                ai_player = self.ai_manager.get_ai_player(player.player_id)
                if ai_player:
                    content = await ai_player.generate_speech("SHERIFF_SPEECH")
                else:
                    content = "请投票给我！"

            await self.ui.show_speech(player.player_id, player.name, content)

            # 广播警长竞选发言给所有AI玩家
            self.ai_manager.broadcast_speech(player.player_id, content, "SHERIFF_SPEECH")

            self.game_record.record_sheriff_speech(round_number, player.player_id, content)

    async def execute_sheriff_vote(self) -> None:
        """执行警长投票（并行收集所有投票）"""
        round_number = self.state_machine.round_number
        candidates = self.sheriff_system.candidates
        alive_players = self.get_alive_players()

        self.ui.show_phase_banner("警长投票", "开始投票选举警长...")

        # 显示候选人
        candidate_players = [p for p in alive_players if p.player_id in candidates]
        self.ui.show_candidates(candidate_players)

        # 获取可投票的玩家列表（非候选人）
        voters = [p for p in alive_players if p.player_id not in candidates]
        votes: Dict[int, Optional[int]] = {}  # voter_id -> target_id

        # 收集所有AI玩家的投票
        ai_targets_map: Dict[int, List[Dict[str, Any]]] = {}
        ai_voter_ids: List[int] = []
        targets = [{"id": c, "name": self.get_player(c).name} for c in candidates]

        for voter in voters:
            if voter.player_id != self._human_player_id:
                ai_voter_ids.append(voter.player_id)
                ai_targets_map[voter.player_id] = targets

        # 并行获取所有AI玩家的投票决策
        self.ui.system_message("AI玩家正在投票中...")
        ai_decisions = await self.ai_manager.batch_decisions(
            player_ids=ai_voter_ids,
            action_type="sheriff_vote",
            available_targets_map=ai_targets_map,
        )

        # 处理AI投票结果
        for player_id, decision in ai_decisions.items():
            votes[player_id] = decision.target_id

        # 处理人类玩家投票
        human_voter = next((p for p in voters if p.player_id == self._human_player_id), None)
        if human_voter:
            target_id = await self.human_player.vote(candidate_players, "sheriff")
            votes[human_voter.player_id] = target_id

        # 按玩家编号顺序显示投票结果并记录
        for voter in voters:
            target_id = votes.get(voter.player_id)
            self.sheriff_system.cast_vote(voter.player_id, target_id)
            self.game_record.record_sheriff_vote(round_number, voter.player_id, target_id)

            target_name = self.get_player(target_id).name if target_id else "弃票"
            self.ui.show_vote(voter.player_id, voter.name, target_id, target_name)

        # 显示最终票数
        self.ui.update_vote_display(candidate_players)

        # 计票
        result = self.sheriff_system.count_votes()

        if result.is_tie:
            # 平票时随机选一个
            winner_id = random.choice(result.tie_candidates)
            self.ui.system_message(f"平票！随机选择 {winner_id} 号当选警长")
        elif result.elected_id:
            winner_id = result.elected_id
        else:
            winner_id = None

        if winner_id:
            self.sheriff_system.elect_sheriff(winner_id, self.players)
            winner = self.get_player(winner_id)
            self.ui.success(f"{winner.display_name} 当选警长！")
            self.game_record.record_sheriff_elected(round_number, winner_id, result.vote_counts)
        else:
            self.sheriff_system.skip_election()
            self.ui.system_message("无人当选警长")

        # 标记警长竞选已完成
        self.state_machine.set_context("sheriff_election_done", True)

    async def execute_discussion(self) -> None:
        """执行讨论环节（两轮讨论）"""
        round_number = self.state_machine.round_number
        alive_players = self.get_alive_players()
        # 按玩家编号排序，确保从1号玩家开始
        alive_players_sorted = sorted(alive_players, key=lambda p: p.player_id)

        # 确定发言顺序
        if self.sheriff_system.sheriff_id:
            # 从警长开始
            sheriff_idx = next(
                (i for i, p in enumerate(alive_players_sorted) if p.player_id == self.sheriff_system.sheriff_id),
                0
            )
            ordered_players = alive_players_sorted[sheriff_idx:] + alive_players_sorted[:sheriff_idx]
        else:
            # 没有警长时，从1号玩家开始按顺序发言
            ordered_players = alive_players_sorted

        # 进行两轮讨论
        for discussion_round in range(1, 3):
            self.ui.show_phase_banner(
                f"自由讨论 第{discussion_round}轮",
                f"玩家依次发言... ({discussion_round}/2)"
            )

            previous_speeches = []
            for i, player in enumerate(ordered_players):
                if player.player_id == self._human_player_id:
                    content = await self.human_player.make_speech(
                        round_number,
                        i + 1,
                        len(ordered_players),
                    )
                else:
                    ai_player = self.ai_manager.get_ai_player(player.player_id)
                    if ai_player:
                        content = await ai_player.generate_speech(
                            "DISCUSSION",
                            context={"discussion_round": discussion_round},
                            previous_speeches=previous_speeches,
                        )
                    else:
                        content = "我暂时没有什么要说的。"

                await self.ui.show_speech(player.player_id, player.name, content)
                previous_speeches.append(f"{player.player_id}号: {content}")

                # 广播给所有AI
                self.ai_manager.broadcast_speech(player.player_id, content, "DISCUSSION")
                self.game_record.record_speech(
                    round_number,
                    player.player_id,
                    content,
                    f"DISCUSSION_ROUND_{discussion_round}"
                )

    async def execute_vote(self) -> None:
        """执行投票（并行收集所有投票）"""
        round_number = self.state_machine.round_number
        alive_players = self.get_alive_players()

        self.ui.show_phase_banner("投票环节", "开始投票...")
        self.ui.show_candidates(alive_players)

        vote_counts: Dict[int, float] = {p.player_id: 0 for p in alive_players}
        votes: Dict[int, Optional[int]] = {}  # player_id -> target_id

        # 收集所有AI玩家的目标列表
        ai_targets_map: Dict[int, List[Dict[str, Any]]] = {}
        ai_player_ids: List[int] = []

        for player in alive_players:
            targets = [
                {"id": p.player_id, "name": p.name}
                for p in alive_players
                if p.player_id != player.player_id
            ]
            if player.player_id != self._human_player_id:
                ai_player_ids.append(player.player_id)
                ai_targets_map[player.player_id] = targets

        # 并行获取所有AI玩家的投票决策
        self.ui.system_message("AI玩家正在投票中...")
        ai_decisions = await self.ai_manager.batch_decisions(
            player_ids=ai_player_ids,
            action_type="vote",
            available_targets_map=ai_targets_map,
        )

        # 处理AI投票结果
        for player_id, decision in ai_decisions.items():
            votes[player_id] = decision.target_id

        # 处理人类玩家投票
        human_player = next((p for p in alive_players if p.player_id == self._human_player_id), None)
        if human_player:
            targets = [p for p in alive_players if p.player_id != human_player.player_id]
            target_id = await self.human_player.vote(targets, "exile")
            votes[human_player.player_id] = target_id

        # 按玩家编号顺序显示投票结果
        for player in alive_players:
            target_id = votes.get(player.player_id)
            weight = self.sheriff_system.get_vote_weight(player.player_id)

            if target_id and target_id in vote_counts:
                vote_counts[target_id] += weight

            self.game_record.record_vote(round_number, player.player_id, target_id, weight)
            self.ai_manager.broadcast_vote(player.player_id, target_id, "exile", "VOTE")

            target_name = self.get_player(target_id).name if target_id else "弃票"
            self.ui.show_vote(player.player_id, player.name, target_id, target_name, weight)

        # 显示最终投票结果
        self.ui.update_vote_display(alive_players)

        # 存储投票结果
        self.state_machine.set_context("vote_counts", vote_counts)

    async def execute_vote_result(self) -> None:
        """执行投票结果"""
        round_number = self.state_machine.round_number
        vote_counts = self.state_machine.get_context("vote_counts", {})

        # 找出最高票
        if not vote_counts:
            self.state_machine.set_context("vote_has_execution", False)
            return

        max_votes = max(vote_counts.values())
        if max_votes == 0:
            self.ui.system_message("无人被投票，跳过处决")
            self.state_machine.set_context("vote_has_execution", False)
            return

        top_candidates = [pid for pid, votes in vote_counts.items() if votes == max_votes]

        if len(top_candidates) > 1:
            # 平票
            self.ui.system_message(f"平票！{top_candidates} 号玩家票数相同")
            executed_id = None
            is_tie = True
        else:
            executed_id = top_candidates[0]
            is_tie = False

        self.game_record.record_vote_result(round_number, vote_counts, executed_id, is_tie)

        if executed_id:
            player = self.get_player(executed_id)
            if player:
                player.kill(DeathReason.VOTE_OUT, round_number)
                self.ui.system_message(f"{player.display_name} 被投票出局！")

                # 广播死亡事件给所有AI玩家
                self.ai_manager.broadcast_death(executed_id, DeathReason.VOTE_OUT.value, "VOTE_RESULT")

                # 显示投票结果
                self.ui.show_vote_result([p for p in self.players if p.player_id in vote_counts], executed_id, is_tie)

                # 检查是否是猎人
                if player.role_type == RoleType.HUNTER and player.death_reason.can_hunter_shoot:
                    self.state_machine.set_context("hunter_can_shoot", True)
                    self.state_machine.set_context("hunter_id", player.player_id)

                # 更新状态机
                self._night_result.deaths = [{
                    "player_id": player.player_id,
                    "name": player.name,
                    "reason": DeathReason.VOTE_OUT.value,
                }]

        self.state_machine.set_context("vote_has_execution", executed_id is not None)
        # 标记这次遗言是从投票出局触发的
        if executed_id is not None:
            self.state_machine.set_context("last_words_from_vote", True)
        # 标记这次检查胜利不是从死亡事件进入的（而是从投票进入）
        if executed_id is None:
            self.state_machine.set_context("check_win_from_death", False)

    # ========== 胜负检查 ==========

    async def execute_check_win(self) -> None:
        """检查胜负条件"""
        alive_players = self.get_alive_players()

        # 统计存活阵营
        alive_wolves = [p for p in alive_players if p.is_werewolf]
        alive_villagers = [p for p in alive_players if p.is_villager_faction]

        winner = None

        # 狼人全死 -> 好人胜利
        if not alive_wolves:
            winner = WinCondition.VILLAGER_WIN

        # 狼人数量 >= 好人数量 -> 狼人胜利
        elif len(alive_wolves) >= len(alive_villagers):
            winner = WinCondition.WEREWOLF_WIN

        if winner:
            self.state_machine.set_context("game_over", True)
            self.state_machine.set_context("winner", winner.value)
        else:
            self.state_machine.set_context("game_over", False)

    # ========== 复盘讨论 ==========

    async def execute_review(
        self,
        winner_name: str,
        players: List["Player"],
    ) -> None:
        """
        执行游戏结束后的复盘讨论

        Args:
            winner_name: 胜利方名称
            players: 所有玩家列表
        """
        self.ui.show_phase_banner("复盘讨论", "揭示身份后的自由交流")

        # 构建所有玩家身份信息
        all_roles_text = self._build_all_roles_text(players)

        # 构建游戏摘要
        game_summary = self._build_game_summary()

        # 按玩家编号排序
        ordered_players = sorted(players, key=lambda p: p.player_id)

        previous_speeches = []

        # 所有玩家依次发言复盘（包括死亡玩家）
        for i, player in enumerate(ordered_players):
            # 获取该玩家的角色信息
            role_name = player.role_type.display_name if player.role_type else "未知"

            # 构建复盘上下文
            review_context = {
                "winner": winner_name,
                "all_roles": all_roles_text,
                "my_role": role_name,
                "game_summary": game_summary,
            }

            if player.player_id == self._human_player_id:
                # 人类玩家输入
                self.ui.print(f"\n[cyan]轮到你发言复盘了（你的身份是 {role_name}）[/cyan]")
                content = await self.human_player.make_speech(
                    round_number=0,  # 复盘阶段
                    speech_order=i + 1,
                    total_speakers=len(ordered_players),
                    prompt_text="请发表你的复盘感想（可直接回车跳过）：",
                )
                if not content or content.strip() == "":
                    content = "我没什么要说的，大家打得都不错。"
            else:
                # AI玩家生成复盘发言
                ai_player = self.ai_manager.get_ai_player(player.player_id)
                if ai_player:
                    content = await ai_player.generate_speech(
                        "REVIEW",
                        context=review_context,
                        previous_speeches=previous_speeches,
                    )
                else:
                    content = "这局游戏很精彩，学到了很多。"

            # 显示发言（带角色标签）
            status = "存活" if player.is_alive else "已出局"
            await self.ui.show_review_speech(
                player.player_id,
                player.name,
                role_name,
                status,
                content,
            )

            previous_speeches.append(f"{player.player_id}号({role_name}): {content}")

            # 记录复盘发言
            self.game_record.record_speech(
                round_number=0,
                speaker_id=player.player_id,
                content=content,
                phase="REVIEW",
            )

        self.ui.show_divider("复盘结束")

    def _build_all_roles_text(self, players: List["Player"]) -> str:
        """构建所有玩家身份文本"""
        lines = []
        for player in sorted(players, key=lambda p: p.player_id):
            role_name = player.role_type.display_name if player.role_type else "未知"
            faction = player.faction.value if player.faction else "未知"
            status = "存活" if player.is_alive else "已出局"
            lines.append(f"{player.player_id}号 {player.name}: {role_name}（{faction}阵营，{status}）")
        return "\n".join(lines)

    def _build_game_summary(self) -> str:
        """构建游戏摘要"""
        round_number = self.state_machine.round_number
        summary_parts = [f"游戏共进行了 {round_number} 轮。"]

        # 获取死亡记录摘要
        death_records = self.game_record.get_death_records()
        if death_records:
            summary_parts.append("死亡顺序：")
            for record in death_records:
                summary_parts.append(
                    f"  第{record.get('round', '?')}轮 - "
                    f"{record.get('player_id', '?')}号 "
                    f"({record.get('reason', '未知原因')})"
                )

        return "\n".join(summary_parts)
