"""
游戏主引擎
整合所有游戏组件，控制游戏主流程
"""
from __future__ import annotations
import asyncio
import uuid
import random
import logging
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field

from config.settings import get_settings, GameConfig
from models.enums import (
    GamePhase,
    GameState,
    RoleType,
    PlayerType,
    PersonalityType,
    WinCondition,
    Faction,
)
from models.player import Player
from models.roles import Werewolf, Seer, Witch, Guard, Hunter, Villager
from core.state_machine import GameStateMachine
from core.phase_manager import PhaseManager
from core.sheriff_system import SheriffSystem
from core.game_record import GameRecord
from ai.ai_player import AIPlayer, AIPlayerManager
from ai.llm_client import get_llm_client
from human.human_player import HumanPlayer, get_human_player
from ui.terminal_ui import TerminalUI, get_terminal_ui

logger = logging.getLogger(__name__)


# AI玩家不再使用名称，只使用编号


@dataclass
class GameContext:
    """游戏上下文"""
    game_id: str = ""
    round_number: int = 0
    is_night: bool = True
    alive_count: int = 0
    wolf_count: int = 0
    villager_count: int = 0


class GameEngine:
    """
    游戏主引擎

    整合所有游戏组件：
    - 状态机管理
    - 玩家管理
    - AI管理
    - UI管理
    - 游戏记录
    """

    def __init__(
        self,
        config: Optional[GameConfig] = None,
        ui: Optional[TerminalUI] = None,
    ):
        self.config = config or get_settings().game
        self.ui = ui or get_terminal_ui()

        # 游戏状态
        self.game_id: str = ""
        self.players: List[Player] = []
        self.human_player_id: Optional[int] = None

        # 核心组件
        self.state_machine = GameStateMachine()
        self.sheriff_system = SheriffSystem(vote_weight=self.config.sheriff_vote_weight)
        self.game_record = GameRecord()
        self.ai_manager = AIPlayerManager(llm_client=get_llm_client())
        self.human_player: Optional[HumanPlayer] = None

        # 阶段管理器（延迟初始化）
        self.phase_manager: Optional[PhaseManager] = None

        # 游戏上下文
        self.context = GameContext()

    async def start_new_game(
        self,
        human_role: Optional[RoleType] = None,
    ) -> None:
        """
        开始新游戏

        Args:
            human_role: 人类玩家选择的角色（None表示随机）
        """
        self.game_id = str(uuid.uuid4())[:8]
        self.context.game_id = self.game_id

        logger.info(f"开始新游戏: {self.game_id}")

        # 初始化流程
        await self._init_game()
        human_role = await self._setup_players(human_role)
        await self._assign_roles(human_role)

        # 初始化阶段管理器
        self.phase_manager = PhaseManager(
            players=self.players,
            state_machine=self.state_machine,
            ui=self.ui,
            game_record=self.game_record,
            sheriff_system=self.sheriff_system,
            ai_manager=self.ai_manager,
            human_player=self.human_player,
        )
        self.phase_manager.set_human_player_id(self.human_player_id)
        self.phase_manager.cache_roles()

        # 开始游戏循环
        await self._game_loop()

    async def _init_game(self) -> None:
        """初始化游戏"""
        self.state_machine.reset()
        self.sheriff_system.reset()
        self.players.clear()

        self.ui.clear_screen()
        self.ui.show_welcome()
        await asyncio.sleep(1)

        # 转换到设置阶段
        self.state_machine.advance()  # INIT -> SETUP

    async def _setup_players(self, human_role: Optional[RoleType] = None) -> RoleType:
        """设置玩家，返回人类玩家选择的角色"""
        self.state_machine.advance()  # SETUP -> ROLE_SELECT

        # 获取人类玩家控制器
        self.human_player = get_human_player()

        # 如果没有指定角色，让玩家选择
        if human_role is None:
            available_roles = list(RoleType)
            human_role = await self.human_player.select_role(available_roles)

        # 创建所有玩家
        total = self.config.total_players

        # 人类玩家固定在11号位置
        human_position = total  # 11号
        self.human_player_id = human_position

        # 使用不同的性格类型
        personality_types = list(PersonalityType)
        random.shuffle(personality_types)

        personality_idx = 0

        for i in range(1, total + 1):
            if i == human_position:
                # 人类玩家 - 只使用编号显示
                player = Player(
                    player_id=i,
                    name="你",
                    player_type=PlayerType.HUMAN,
                )
            else:
                # AI玩家 - 使用不同的性格类型
                player = Player(
                    player_id=i,
                    name=f"玩家{i}",  # 只使用编号
                    player_type=PlayerType.AI,
                    personality=personality_types[personality_idx % len(personality_types)],
                )
                personality_idx += 1

            self.players.append(player)

        # 设置UI
        self.ui.set_players(self.players)
        self.ui.set_human_player(human_position)

        logger.info(f"创建了 {total} 个玩家，人类玩家位于 {human_position} 号位")

        return human_role

    async def _assign_roles(self, human_role: Optional[RoleType] = None) -> None:
        """分配角色，确保人类玩家获得选择的角色"""
        self.state_machine.advance()  # ROLE_SELECT -> ROLE_ASSIGN

        # 创建角色实例
        roles = []
        for _ in range(self.config.werewolf_count):
            roles.append(Werewolf())
        for _ in range(self.config.seer_count):
            roles.append(Seer())
        for _ in range(self.config.witch_count):
            roles.append(Witch())
        for _ in range(self.config.guard_count):
            roles.append(Guard())
        for _ in range(self.config.hunter_count):
            roles.append(Hunter())
        for _ in range(self.config.villager_count):
            roles.append(Villager())

        # 找出人类玩家
        human_player = next((p for p in self.players if p.player_id == self.human_player_id), None)

        # 如果人类玩家选择了特定角色，确保他们获得该角色
        human_assigned_role = None
        if human_role and human_player:
            # 从角色列表中找到对应的角色实例
            for i, role in enumerate(roles):
                if role.role_type == human_role:
                    human_assigned_role = roles.pop(i)
                    break

            if human_assigned_role is None:
                # 如果没有找到对应角色（可能配置不包含该角色），随机分配
                logger.warning(f"选择的角色 {human_role.display_name} 不在配置中，将随机分配")

        # 随机打乱剩余角色
        random.shuffle(roles)

        # 分配角色
        role_idx = 0
        for player in self.players:
            if player.player_id == self.human_player_id and human_assigned_role:
                # 人类玩家获得选择的角色
                player.assign_role(human_assigned_role)
            else:
                # 其他玩家随机分配
                player.assign_role(roles[role_idx])
                role_idx += 1

        # 收集狼人信息
        wolf_ids = [p.player_id for p in self.players if p.is_werewolf]

        # 初始化AI玩家
        for player in self.players:
            if player.is_ai:
                ai_player = self.ai_manager.create_ai_player(
                    player_id=player.player_id,
                    player_name=player.name,
                    personality_type=player.personality,
                )
                ai_player.set_role(
                    player.role_type,
                    wolf_teammates=wolf_ids if player.is_werewolf else None,
                )

                # 初始化玩家知识
                player_info = [
                    {"id": p.player_id, "name": p.name}
                    for p in self.players
                ]
                ai_player.init_player_knowledge(player_info)

        # 绑定人类玩家
        if human_player:
            self.human_player.bind_player(human_player)
            if human_player.is_werewolf:
                self.human_player.set_context("wolf_teammates", wolf_ids)

            # 显示角色信息
            self.ui.show_role_reveal(
                role_type=human_player.role_type.value,
                role_name=human_player.role_type.display_name,
                faction=human_player.faction.display_name,
                faction_color=human_player.faction.color,
                extra_info=f"你的狼人同伴: {wolf_ids}" if human_player.is_werewolf else "",
            )
            await asyncio.sleep(3)

        # 初始化游戏记录
        players_info = {
            p.player_id: {
                "name": p.name,
                "role_type": p.role_type.value,
                "player_type": p.player_type.value,
                "personality": p.personality.value if p.personality else None,
            }
            for p in self.players
        }
        self.game_record.start_game(self.game_id, players_info, self.human_player_id)

        logger.info("角色分配完成")

    async def _game_loop(self) -> None:
        """游戏主循环"""
        # 进入第一个夜晚
        self.state_machine.advance()  # ROLE_ASSIGN -> NIGHT_START

        while self.state_machine.game_state == GameState.RUNNING:
            current_phase = self.state_machine.current_phase

            try:
                await self._execute_phase(current_phase)
            except Exception as e:
                logger.error(f"阶段执行错误: {current_phase.name} - {e}")
                import traceback
                traceback.print_exc()

            # 检查是否游戏结束
            if self.state_machine.game_state == GameState.FINISHED:
                break

            # 自动前进到下一阶段
            if not self.state_machine.advance():
                logger.warning(f"无法从 {current_phase.name} 前进")
                break

        # 游戏结束
        await self._end_game()

    async def _execute_phase(self, phase: GamePhase) -> None:
        """执行特定阶段"""
        logger.info(f"执行阶段: {phase.name}")

        # 记录阶段变化
        old_phase = self.state_machine.phase_history[-1].name if self.state_machine.phase_history else "INIT"
        self.game_record.record_phase_change(old_phase, phase.name, self.state_machine.round_number)

        # 根据阶段执行对应逻辑
        phase_handlers = {
            GamePhase.NIGHT_START: self.phase_manager.execute_night_start,
            GamePhase.GUARD_ACTION: self.phase_manager.execute_guard_action,
            GamePhase.WOLF_ACTION: self.phase_manager.execute_wolf_action,
            GamePhase.WITCH_ACTION: self.phase_manager.execute_witch_action,
            GamePhase.SEER_ACTION: self.phase_manager.execute_seer_action,
            GamePhase.NIGHT_END: self.phase_manager.execute_night_end,
            GamePhase.DAY_START: self.phase_manager.execute_day_start,
            GamePhase.DEATH_ANNOUNCE: self.phase_manager.execute_death_announce,
            GamePhase.LAST_WORDS: self.phase_manager.execute_last_words,
            GamePhase.HUNTER_SHOT: self.phase_manager.execute_hunter_shot,
            GamePhase.SHERIFF_ELECT: self.phase_manager.execute_sheriff_elect,
            GamePhase.SHERIFF_SPEECH: self.phase_manager.execute_sheriff_speech,
            GamePhase.SHERIFF_VOTE: self.phase_manager.execute_sheriff_vote,
            GamePhase.DISCUSSION: self.phase_manager.execute_discussion,
            GamePhase.VOTE: self.phase_manager.execute_vote,
            GamePhase.VOTE_RESULT: self.phase_manager.execute_vote_result,
            GamePhase.CHECK_WIN: self.phase_manager.execute_check_win,
        }

        handler = phase_handlers.get(phase)
        if handler:
            await handler()

    async def _end_game(self) -> None:
        """结束游戏"""
        winner = self.state_machine.get_context("winner", WinCondition.NONE.value)

        # 计算统计数据
        stats = self.game_record.generate_statistics()

        # 记录结束
        self.game_record.end_game(winner, stats)

        # 显示结果
        is_werewolf_win = winner == WinCondition.WEREWOLF_WIN.value
        winner_name = "狼人阵营" if is_werewolf_win else "好人阵营"

        self.ui.show_game_over(winner_name, is_werewolf_win)

        # 显示所有玩家身份
        await asyncio.sleep(2)
        self._reveal_all_roles()

        # 显示统计 - 使用 or 0 来处理 None 值
        duration = stats.get("duration") or 0
        self.ui.show_game_summary({
            "胜利方": winner_name,
            "总回合数": stats.get("total_rounds") or 0,
            "游戏时长": f"{int(duration / 60)} 分钟",
            "狼人击杀": stats.get("death_summary", {}).get("wolf_kills") or 0,
            "投票出局": stats.get("death_summary", {}).get("votes") or 0,
        })

        logger.info(f"游戏结束: {winner_name} 胜利")

        # 执行复盘讨论
        await asyncio.sleep(1)
        await self._execute_review(winner_name)

    async def _execute_review(self, winner_name: str) -> None:
        """执行复盘讨论"""
        self.ui.print("\n[bold cyan]是否进行复盘讨论？[/bold cyan]")
        self.ui.print("[dim]复盘时会揭示所有玩家身份，让AI玩家们分享他们的想法和策略[/dim]\n")

        try:
            # 简单的确认提示
            response = input("按回车开始复盘，输入 'n' 跳过: ").strip().lower()
            if response == 'n':
                self.ui.print("[dim]跳过复盘讨论[/dim]")
                return
        except (EOFError, KeyboardInterrupt):
            self.ui.print("[dim]跳过复盘讨论[/dim]")
            return

        # 调用 phase_manager 执行复盘
        await self.phase_manager.execute_review(winner_name, self.players)

    def _reveal_all_roles(self) -> None:
        """揭示所有玩家身份"""
        self.ui.show_divider("玩家身份揭晓")

        for player in self.players:
            role_name = player.role_type.display_name if player.role_type else "未知"
            faction_color = player.faction.color if player.faction else "white"
            status = "存活" if player.is_alive else "死亡"

            self.ui.print(
                f"  {player.player_id}号: "
                f"[{faction_color}]{role_name}[/{faction_color}] ({status})"
            )

    # ========== 存档功能 ==========

    def save_game(self, filepath: str) -> bool:
        """
        保存游戏

        Args:
            filepath: 存档文件路径

        Returns:
            是否保存成功
        """
        try:
            from save.save_manager import SaveManager
            save_manager = SaveManager()
            return save_manager.save_game(self, filepath)
        except Exception as e:
            logger.error(f"保存游戏失败: {e}")
            return False

    @classmethod
    def load_game(cls, filepath: str) -> Optional["GameEngine"]:
        """
        加载游戏

        Args:
            filepath: 存档文件路径

        Returns:
            游戏引擎实例
        """
        try:
            from save.save_manager import SaveManager
            save_manager = SaveManager()
            return save_manager.load_game(filepath)
        except Exception as e:
            logger.error(f"加载游戏失败: {e}")
            return None

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典（用于存档）"""
        return {
            "game_id": self.game_id,
            "human_player_id": self.human_player_id,
            "players": [p.to_dict(include_role=True) for p in self.players],
            "state_machine": self.state_machine.to_dict(),
            "sheriff_system": self.sheriff_system.to_dict(),
            "game_record": self.game_record.to_dict(),
            "ai_manager": self.ai_manager.to_dict(),
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "GameEngine":
        """从字典创建"""
        engine = cls()
        engine.game_id = data["game_id"]
        engine.human_player_id = data.get("human_player_id")

        # 恢复玩家
        from models.roles import create_role_from_type
        for pdata in data.get("players", []):
            player = Player.from_dict(pdata)
            if pdata.get("role_type"):
                role = create_role_from_type(RoleType(pdata["role_type"]))
                player.assign_role(role)
            engine.players.append(player)

        # 恢复组件
        engine.state_machine = GameStateMachine.from_dict(data["state_machine"])
        engine.sheriff_system = SheriffSystem.from_dict(data["sheriff_system"])
        engine.game_record = GameRecord.from_dict(data["game_record"])
        engine.ai_manager = AIPlayerManager.from_dict(data["ai_manager"])

        return engine
