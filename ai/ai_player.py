"""
AI玩家控制器

管理AI玩家的所有决策和行动
"""
from __future__ import annotations
import asyncio
import random
import logging
from typing import TYPE_CHECKING, Dict, List, Optional, Any, Tuple
from dataclasses import dataclass

from models.enums import (
    RoleType,
    PersonalityType,
    ActionType,
    GamePhase,
    Faction,
)
from ai.llm_client import LLMClient, get_llm_client, LLMResponse
from ai.memory.memory_system import MemorySystem, MemoryType, MemoryImportance
from ai.memory.player_profile import SuspicionLevel
from ai.personalities.traits import get_personality, PersonalityTrait
from ai.prompt_builder import (
    PromptBuilder,
    parse_number_response,
    parse_yes_no_response,
)

if TYPE_CHECKING:
    from models.player import Player

logger = logging.getLogger(__name__)


@dataclass
class AIDecision:
    """AI决策结果"""
    action_type: str
    target_id: Optional[int] = None
    content: Optional[str] = None        # 发言内容
    success: bool = True
    fallback_used: bool = False          # 是否使用了回退策略
    reasoning: str = ""                   # 决策理由


class AIPlayer:
    """
    AI玩家控制器

    管理单个AI玩家的所有行为，包括：
    - 记忆管理
    - 决策生成
    - 发言生成
    - 投票决策
    """

    def __init__(
        self,
        player_id: int,
        player_name: str,
        personality_type: PersonalityType,
        llm_client: Optional[LLMClient] = None,
    ):
        """
        初始化AI玩家

        Args:
            player_id: 玩家ID
            player_name: 玩家名称
            personality_type: 性格类型
            llm_client: LLM客户端（可选，默认使用全局客户端）
        """
        self.player_id = player_id
        self.player_name = player_name
        self.personality_type = personality_type
        self.personality = get_personality(personality_type)

        # LLM客户端
        self.llm_client = llm_client or get_llm_client()

        # 记忆系统
        self.memory = MemorySystem(owner_id=player_id)

        # 角色信息（游戏开始后设置）
        self.role: Optional[str] = None
        self.role_type: Optional[RoleType] = None
        self.faction: Optional[str] = None

        # Prompt构建器（角色设置后初始化）
        self.prompt_builder: Optional[PromptBuilder] = None

        # 狼人队友（仅狼人有）
        self.wolf_teammates: List[int] = []

        # 角色特定状态
        self.has_antidote: bool = True       # 女巫解药
        self.has_poison: bool = True         # 女巫毒药
        self.last_protected: Optional[int] = None  # 守卫上晚守护的人
        self.checked_players: Dict[int, str] = {}  # 预言家查验记录

        # 决策缓存
        self._decision_cache: Dict[str, Any] = {}

    def set_role(
        self,
        role_type: RoleType,
        wolf_teammates: Optional[List[int]] = None,
    ) -> None:
        """
        设置角色信息

        Args:
            role_type: 角色类型
            wolf_teammates: 狼人队友列表（仅狼人有）
        """
        self.role_type = role_type
        self.role = role_type.value
        self.faction = role_type.faction.value

        if wolf_teammates:
            self.wolf_teammates = wolf_teammates

        # 初始化记忆系统角色信息
        self.memory.set_role(self.role, self.faction, wolf_teammates)

        # 初始化Prompt构建器
        self.prompt_builder = PromptBuilder(
            role=self.role,
            personality_type=self.personality_type,
            memory_system=self.memory,
        )

        logger.info(f"AI玩家 {self.player_id} 设置角色为 {role_type.display_name}")

    def init_player_knowledge(self, players: List[Dict[str, Any]]) -> None:
        """
        初始化玩家知识

        Args:
            players: 所有玩家信息列表
        """
        self.memory.init_player_profiles(players)

    def record_event(
        self,
        event_type: str,
        content: str,
        phase: str,
        related_players: Optional[List[int]] = None,
        importance: MemoryImportance = MemoryImportance.MEDIUM,
    ) -> None:
        """
        记录游戏事件

        Args:
            event_type: 事件类型
            content: 事件内容
            phase: 当前阶段
            related_players: 相关玩家
            importance: 重要程度
        """
        memory_type = MemoryType.EVENT
        if event_type == "speech":
            memory_type = MemoryType.SPEECH
        elif event_type == "action":
            memory_type = MemoryType.ACTION

        self.memory.add_memory(
            content=content,
            memory_type=memory_type,
            phase=phase,
            importance=importance,
            related_players=related_players,
            tags=[event_type],
        )

    def record_speech(
        self,
        speaker_id: int,
        content: str,
        phase: str,
        key_points: Optional[List[str]] = None,
    ) -> None:
        """
        记录其他玩家的发言

        Args:
            speaker_id: 发言者ID
            content: 发言内容
            phase: 当前阶段
            key_points: 关键点提取
        """
        self.memory.record_speech(
            speaker_id=speaker_id,
            content=content,
            phase=phase,
            key_points=key_points,
        )

    def record_vote(
        self,
        voter_id: int,
        target_id: Optional[int],
        vote_type: str,
        phase: str,
    ) -> None:
        """记录投票"""
        self.memory.record_vote(
            voter_id=voter_id,
            target_id=target_id,
            vote_type=vote_type,
            phase=phase,
        )

    def record_death(self, player_id: int, reason: str, phase: str) -> None:
        """记录死亡事件"""
        self.memory.record_death(
            player_id=player_id,
            death_reason=reason,
            phase=phase,
        )

    def advance_round(self) -> None:
        """进入下一回合"""
        self.memory.advance_round()
        self._decision_cache.clear()

    async def make_decision(
        self,
        action_type: str,
        available_targets: List[Dict[str, Any]],
        context: Optional[Dict[str, Any]] = None,
    ) -> AIDecision:
        """
        做出决策

        Args:
            action_type: 行动类型
            available_targets: 可选目标列表
            context: 上下文信息

        Returns:
            AIDecision对象
        """
        context = context or {}

        # 添加角色特定信息到上下文
        if action_type == "witch_save":
            context["has_antidote"] = self.has_antidote
        elif action_type == "witch_poison":
            context["has_poison"] = self.has_poison
        elif action_type == "guard_protect":
            context["last_protected"] = self.last_protected
        elif action_type == "wolf_kill":
            context["teammates"] = self.wolf_teammates

        # 获取系统提示词
        system_prompt = self.prompt_builder.get_system_prompt()

        # 获取行动提示词
        action_prompt = self.prompt_builder.get_action_prompt(
            action_type=action_type,
            available_targets=available_targets,
            context=context,
        )

        # 调用LLM
        response = await self.llm_client.chat_async(
            messages=[{"role": "user", "content": action_prompt}],
            system_prompt=system_prompt,
            temperature=0.7 + self.personality.chaos * 0.2,  # 混乱性格温度更高
        )

        # 解析响应
        decision = self._parse_decision(
            response=response,
            action_type=action_type,
            available_targets=available_targets,
        )

        # 记录决策到记忆
        if decision.target_id:
            self.memory.add_memory(
                content=f"决定对{decision.target_id}号执行{action_type}",
                memory_type=MemoryType.ACTION,
                phase=action_type,
                importance=MemoryImportance.HIGH,
                related_players=[decision.target_id],
            )

        return decision

    def _parse_decision(
        self,
        response: LLMResponse,
        action_type: str,
        available_targets: List[Dict[str, Any]],
    ) -> AIDecision:
        """
        解析LLM响应为决策

        Args:
            response: LLM响应
            action_type: 行动类型
            available_targets: 可选目标

        Returns:
            AIDecision对象
        """
        valid_ids = [t["id"] for t in available_targets]

        if not response.success:
            # LLM调用失败，使用回退策略
            return self._fallback_decision(action_type, valid_ids)

        content = response.content

        # 特殊处理是/否类型的决策
        if action_type in ["witch_save", "sheriff_run"]:
            result = parse_yes_no_response(content)
            if result is not None:
                return AIDecision(
                    action_type=action_type,
                    target_id=1 if result else 0,  # 1表示是，0表示否
                    content=content,
                    reasoning=content,
                )
            return self._fallback_decision(action_type, valid_ids)

        # 处理毒药（可以选择不使用）
        if action_type == "witch_poison":
            result = parse_yes_no_response(content)
            if result is False:
                return AIDecision(
                    action_type=action_type,
                    target_id=None,
                    content=content,
                    reasoning="选择不使用毒药",
                )
            # 继续解析目标

        # 处理猎人开枪（可以选择不开枪）
        if action_type == "hunter_shoot":
            # 只有明确表示不开枪时才返回None
            # 检查是否有明确的不开枪意图（如"放弃开枪"、"不开枪"等）
            no_shoot_keywords = ["放弃开枪", "不开枪", "选择不开", "不带走", "放弃"]
            content_lower = content.lower()
            if any(kw in content_lower for kw in no_shoot_keywords):
                return AIDecision(
                    action_type=action_type,
                    target_id=None,
                    content=content,
                    reasoning="选择不开枪",
                )
            # 不再使用 parse_yes_no_response，因为会误判含有"不"字的正常回复

        # 处理弃票
        if action_type == "vote":
            if any(kw in content for kw in ["弃权", "弃票", "不投"]):
                return AIDecision(
                    action_type=action_type,
                    target_id=None,
                    content=content,
                    reasoning="选择弃票",
                )

        # 解析目标ID
        target_id = parse_number_response(content, valid_ids)

        if target_id is not None:
            return AIDecision(
                action_type=action_type,
                target_id=target_id,
                content=content,
                reasoning=content,
            )

        # 解析失败，使用回退策略
        return self._fallback_decision(action_type, valid_ids)

    def _fallback_decision(
        self,
        action_type: str,
        valid_ids: List[int],
    ) -> AIDecision:
        """
        回退决策策略

        当LLM调用失败或解析失败时使用

        Args:
            action_type: 行动类型
            valid_ids: 有效目标ID列表

        Returns:
            AIDecision对象
        """
        logger.warning(f"AI玩家 {self.player_id} 使用回退策略进行 {action_type}")

        # 基于性格的决策偏好
        if action_type == "wolf_kill":
            # 狼人倾向于杀可疑的神职
            suspicious = self.memory.get_suspicious_players(1)
            if suspicious and suspicious[0].player_id in valid_ids:
                target = suspicious[0].player_id
            else:
                target = random.choice(valid_ids) if valid_ids else None

        elif action_type == "seer_check":
            # 预言家倾向于查最可疑的人
            suspicious = self.memory.get_suspicious_players(3)
            unchecked = [p for p in suspicious if p.player_id not in self.checked_players]
            if unchecked and unchecked[0].player_id in valid_ids:
                target = unchecked[0].player_id
            else:
                target = random.choice(valid_ids) if valid_ids else None

        elif action_type == "witch_save":
            # 女巫倾向于在前期救人
            if self.memory.current_round <= 2:
                return AIDecision(
                    action_type=action_type,
                    target_id=1,  # 是
                    fallback_used=True,
                    reasoning="前期倾向于救人",
                )
            return AIDecision(
                action_type=action_type,
                target_id=0,  # 否
                fallback_used=True,
                reasoning="后期保留解药",
            )

        elif action_type == "witch_poison":
            # 女巫谨慎使用毒药
            return AIDecision(
                action_type=action_type,
                target_id=None,
                fallback_used=True,
                reasoning="谨慎使用毒药",
            )

        elif action_type == "guard_protect":
            # 守卫保护最可信的人
            trusted = self.memory.get_trusted_players(1)
            if trusted and trusted[0].player_id in valid_ids:
                target = trusted[0].player_id
            else:
                # 避免保护上晚保护的人
                available = [i for i in valid_ids if i != self.last_protected]
                target = random.choice(available) if available else random.choice(valid_ids)

        elif action_type == "vote":
            # 投票给最可疑的人
            suspicious = self.memory.get_suspicious_players(1)
            if suspicious and suspicious[0].player_id in valid_ids:
                target = suspicious[0].player_id
            else:
                target = random.choice(valid_ids) if valid_ids else None

        elif action_type == "sheriff_run":
            # 根据性格决定是否参与竞选
            if self.personality.social > 0.6 or self.personality.aggression > 0.6:
                return AIDecision(
                    action_type=action_type,
                    target_id=1,
                    fallback_used=True,
                    reasoning="性格倾向参与竞选",
                )
            return AIDecision(
                action_type=action_type,
                target_id=0,
                fallback_used=True,
                reasoning="性格倾向不参与竞选",
            )

        elif action_type == "hunter_shoot":
            # 猎人开枪给最可疑的人
            suspicious = self.memory.get_suspicious_players(1)
            if suspicious and suspicious[0].player_id in valid_ids:
                target = suspicious[0].player_id
            else:
                target = random.choice(valid_ids) if valid_ids else None

        else:
            target = random.choice(valid_ids) if valid_ids else None

        return AIDecision(
            action_type=action_type,
            target_id=target,
            fallback_used=True,
            reasoning="使用回退策略",
        )

    async def generate_speech(
        self,
        phase: str,
        context: Optional[Dict[str, Any]] = None,
        previous_speeches: Optional[List[str]] = None,
    ) -> str:
        """
        生成发言

        Args:
            phase: 当前阶段
            context: 上下文信息
            previous_speeches: 之前的发言

        Returns:
            发言内容
        """
        context = context or {}
        previous_speeches = previous_speeches or []

        # 获取系统提示词
        system_prompt = self.prompt_builder.get_system_prompt()

        # 获取发言提示词
        speech_prompt = self.prompt_builder.get_speech_prompt(
            phase=phase,
            context=context,
            previous_speeches=previous_speeches,
        )

        # 调用LLM
        response = await self.llm_client.chat_async(
            messages=[{"role": "user", "content": speech_prompt}],
            system_prompt=system_prompt,
            temperature=0.8 + self.personality.chaos * 0.15,
            max_tokens=200,  # 限制发言长度
        )

        if response.success and response.content:
            speech = response.content.strip()
            # 移除可能的引号或前缀
            speech = self._clean_speech(speech)
            return speech

        # 回退发言
        return self._fallback_speech(phase)

    def _clean_speech(self, speech: str) -> str:
        """清理发言内容"""
        # 移除常见的前缀
        prefixes_to_remove = [
            "发言：", "我的发言：", "发言内容：",
            '"', "'", "「", "」", """, """,
        ]
        for prefix in prefixes_to_remove:
            if speech.startswith(prefix):
                speech = speech[len(prefix):]
            if speech.endswith(prefix):
                speech = speech[:-len(prefix)]

        return speech.strip()

    def _fallback_speech(self, phase: str) -> str:
        """回退发言"""
        fallback_speeches = {
            "DISCUSSION": [
                "我还在观察，暂时没有特别的发现。",
                "大家说得都有道理，我需要再想想。",
                "我觉得我们应该仔细分析一下。",
            ],
            "SHERIFF_SPEECH": [
                "我支持大家的选择。",
                "我觉得我们需要一个冷静的警长。",
                "我选择观望一下。",
            ],
            "LAST_WORDS": [
                "希望好人能赢。",
                "相信我说的话。",
                "我已经尽力了。",
            ],
        }

        speeches = fallback_speeches.get(phase, ["我没什么要说的。"])
        return random.choice(speeches)

    async def analyze_situation(self) -> Dict[str, Any]:
        """
        分析当前局势

        Returns:
            分析结果
        """
        # 获取分析提示词
        situation = f"存活玩家: {self.memory.get_alive_player_ids()}"
        analysis_prompt = self.prompt_builder.get_analysis_prompt(situation)

        system_prompt = self.prompt_builder.get_system_prompt()

        response = await self.llm_client.chat_async(
            messages=[{"role": "user", "content": analysis_prompt}],
            system_prompt=system_prompt,
            temperature=0.5,
        )

        if response.success:
            # 尝试解析JSON响应
            try:
                import json
                return json.loads(response.content)
            except json.JSONDecodeError:
                pass

        # 返回基于记忆的简单分析
        suspicious = self.memory.get_suspicious_players(3)
        trusted = self.memory.get_trusted_players(3)

        return {
            "suspicious_players": [
                {"player_id": p.player_id, "reason": "基于观察", "confidence": 0.5}
                for p in suspicious
            ],
            "trusted_players": [
                {"player_id": p.player_id, "reason": "基于观察", "confidence": 0.5}
                for p in trusted
            ],
            "strategy": "继续观察",
        }

    def update_after_seer_check(self, target_id: int, result: str) -> None:
        """
        预言家查验后更新

        Args:
            target_id: 被查验玩家ID
            result: 查验结果
        """
        self.checked_players[target_id] = result
        self.memory.record_seer_check(target_id, result, "SEER_ACTION")

    def update_after_witch_action(self, used_antidote: bool, used_poison: bool) -> None:
        """
        女巫行动后更新

        Args:
            used_antidote: 是否使用了解药
            used_poison: 是否使用了毒药
        """
        if used_antidote:
            self.has_antidote = False
        if used_poison:
            self.has_poison = False

    def update_after_guard_action(self, protected_id: int) -> None:
        """
        守卫行动后更新

        Args:
            protected_id: 守护的玩家ID
        """
        self.last_protected = protected_id

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典（用于存档）"""
        return {
            "player_id": self.player_id,
            "player_name": self.player_name,
            "personality_type": self.personality_type.value,
            "role": self.role,
            "faction": self.faction,
            "wolf_teammates": self.wolf_teammates,
            "has_antidote": self.has_antidote,
            "has_poison": self.has_poison,
            "last_protected": self.last_protected,
            "checked_players": self.checked_players,
            "memory": self.memory.to_dict(),
        }

    @classmethod
    def from_dict(
        cls,
        data: Dict[str, Any],
        llm_client: Optional[LLMClient] = None,
    ) -> "AIPlayer":
        """从字典创建"""
        ai_player = cls(
            player_id=data["player_id"],
            player_name=data["player_name"],
            personality_type=PersonalityType(data["personality_type"]),
            llm_client=llm_client,
        )
        ai_player.role = data.get("role")
        ai_player.faction = data.get("faction")
        ai_player.wolf_teammates = data.get("wolf_teammates", [])
        ai_player.has_antidote = data.get("has_antidote", True)
        ai_player.has_poison = data.get("has_poison", True)
        ai_player.last_protected = data.get("last_protected")
        ai_player.checked_players = data.get("checked_players", {})

        if data.get("memory"):
            ai_player.memory = MemorySystem.from_dict(data["memory"])

        if ai_player.role:
            ai_player.role_type = RoleType(ai_player.role)
            ai_player.prompt_builder = PromptBuilder(
                role=ai_player.role,
                personality_type=ai_player.personality_type,
                memory_system=ai_player.memory,
            )

        return ai_player


class AIPlayerManager:
    """
    AI玩家管理器

    管理所有AI玩家，支持批量操作和并发控制
    """

    def __init__(self, llm_client: Optional[LLMClient] = None):
        """
        初始化管理器

        Args:
            llm_client: 共享的LLM客户端
        """
        self.llm_client = llm_client or get_llm_client()
        self.ai_players: Dict[int, AIPlayer] = {}
        self._ai_player_count = 0  # 用于追踪创建的AI玩家数量，分配不同模型

    def create_ai_player(
        self,
        player_id: int,
        player_name: str,
        personality_type: PersonalityType,
    ) -> AIPlayer:
        """
        创建AI玩家

        Args:
            player_id: 玩家ID
            player_name: 玩家名称
            personality_type: 性格类型

        Returns:
            新创建的AI玩家
        """
        # 根据AI玩家索引获取对应的模型
        from config.settings import get_settings
        settings = get_settings()
        model = settings.llm.get_model_for_player(self._ai_player_count)

        # 创建使用指定模型的客户端
        player_llm_client = self.llm_client.with_model(model)

        ai_player = AIPlayer(
            player_id=player_id,
            player_name=player_name,
            personality_type=personality_type,
            llm_client=player_llm_client,
        )
        self.ai_players[player_id] = ai_player
        self._ai_player_count += 1

        logger.info(f"AI玩家 {player_id} ({player_name}) 使用模型: {model}")

        return ai_player

    def get_ai_player(self, player_id: int) -> Optional[AIPlayer]:
        """获取AI玩家"""
        return self.ai_players.get(player_id)

    def broadcast_event(
        self,
        event_type: str,
        content: str,
        phase: str,
        related_players: Optional[List[int]] = None,
        importance: MemoryImportance = MemoryImportance.MEDIUM,
    ) -> None:
        """
        向所有AI玩家广播事件

        Args:
            event_type: 事件类型
            content: 事件内容
            phase: 当前阶段
            related_players: 相关玩家
            importance: 重要程度
        """
        for ai_player in self.ai_players.values():
            ai_player.record_event(
                event_type=event_type,
                content=content,
                phase=phase,
                related_players=related_players,
                importance=importance,
            )

    def broadcast_speech(
        self,
        speaker_id: int,
        content: str,
        phase: str,
        key_points: Optional[List[str]] = None,
    ) -> None:
        """
        向所有AI玩家广播发言

        Args:
            speaker_id: 发言者ID
            content: 发言内容
            phase: 当前阶段
            key_points: 关键点
        """
        for ai_player in self.ai_players.values():
            if ai_player.player_id != speaker_id:  # 不记录自己的发言
                ai_player.record_speech(
                    speaker_id=speaker_id,
                    content=content,
                    phase=phase,
                    key_points=key_points,
                )

    def broadcast_vote(
        self,
        voter_id: int,
        target_id: Optional[int],
        vote_type: str,
        phase: str,
    ) -> None:
        """向所有AI玩家广播投票"""
        for ai_player in self.ai_players.values():
            ai_player.record_vote(
                voter_id=voter_id,
                target_id=target_id,
                vote_type=vote_type,
                phase=phase,
            )

    def broadcast_death(self, player_id: int, reason: str, phase: str) -> None:
        """向所有AI玩家广播死亡事件"""
        for ai_player in self.ai_players.values():
            ai_player.record_death(player_id, reason, phase)

    def advance_all_rounds(self) -> None:
        """所有AI玩家进入下一回合"""
        for ai_player in self.ai_players.values():
            ai_player.advance_round()

    async def batch_decisions(
        self,
        player_ids: List[int],
        action_type: str,
        available_targets_map: Dict[int, List[Dict[str, Any]]],
        context_map: Optional[Dict[int, Dict[str, Any]]] = None,
    ) -> Dict[int, AIDecision]:
        """
        批量获取AI决策

        Args:
            player_ids: 需要决策的玩家ID列表
            action_type: 行动类型
            available_targets_map: 每个玩家的可选目标
            context_map: 每个玩家的上下文

        Returns:
            玩家ID到决策的映射
        """
        context_map = context_map or {}

        tasks = []
        for player_id in player_ids:
            ai_player = self.ai_players.get(player_id)
            if ai_player:
                targets = available_targets_map.get(player_id, [])
                context = context_map.get(player_id, {})
                tasks.append((
                    player_id,
                    ai_player.make_decision(action_type, targets, context)
                ))

        # 并发执行
        results = await asyncio.gather(
            *[task[1] for task in tasks],
            return_exceptions=True
        )

        decisions = {}
        for i, (player_id, _) in enumerate(tasks):
            if isinstance(results[i], Exception):
                logger.error(f"AI玩家 {player_id} 决策失败: {results[i]}")
                # 使用回退决策
                ai_player = self.ai_players.get(player_id)
                if ai_player:
                    targets = available_targets_map.get(player_id, [])
                    valid_ids = [t["id"] for t in targets]
                    decisions[player_id] = ai_player._fallback_decision(action_type, valid_ids)
            else:
                decisions[player_id] = results[i]

        return decisions

    async def batch_speeches(
        self,
        player_ids: List[int],
        phase: str,
        context: Optional[Dict[str, Any]] = None,
        previous_speeches: Optional[List[str]] = None,
    ) -> Dict[int, str]:
        """
        批量生成AI发言

        Args:
            player_ids: 需要发言的玩家ID列表
            phase: 当前阶段
            context: 共享上下文
            previous_speeches: 之前的发言

        Returns:
            玩家ID到发言内容的映射
        """
        context = context or {}
        accumulated_speeches = list(previous_speeches or [])

        speeches = {}

        # 按顺序生成发言（每个人能听到前面人的发言）
        for player_id in player_ids:
            ai_player = self.ai_players.get(player_id)
            if ai_player:
                try:
                    speech = await ai_player.generate_speech(
                        phase=phase,
                        context=context,
                        previous_speeches=accumulated_speeches,
                    )
                    speeches[player_id] = speech
                    accumulated_speeches.append(f"{player_id}号: {speech}")
                except Exception as e:
                    logger.error(f"AI玩家 {player_id} 发言生成失败: {e}")
                    speech = ai_player._fallback_speech(phase)
                    speeches[player_id] = speech
                    accumulated_speeches.append(f"{player_id}号: {speech}")

        return speeches

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典（用于存档）"""
        return {
            "ai_players": {
                str(pid): player.to_dict()
                for pid, player in self.ai_players.items()
            }
        }

    @classmethod
    def from_dict(
        cls,
        data: Dict[str, Any],
        llm_client: Optional[LLMClient] = None,
    ) -> "AIPlayerManager":
        """从字典创建"""
        manager = cls(llm_client=llm_client)
        for pid_str, player_data in data.get("ai_players", {}).items():
            ai_player = AIPlayer.from_dict(player_data, llm_client=manager.llm_client)
            manager.ai_players[int(pid_str)] = ai_player
        return manager
