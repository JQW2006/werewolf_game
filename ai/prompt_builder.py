"""
Prompt构建器

为不同决策场景构建适合的Prompt
"""
from typing import Dict, List, Optional, Any
from dataclasses import dataclass

from models.enums import RoleType, ActionType, GamePhase, PersonalityType
from ai.memory.memory_system import MemorySystem
from ai.personalities.traits import get_personality, PersonalityTrait


# 角色技能描述
ROLE_DESCRIPTIONS: Dict[str, str] = {
    "werewolf": """你是【狼人】。
你的目标是杀死所有好人。
- 每晚你和狼人同伴一起选择杀害一名玩家
- 白天你需要伪装成好人，投票处决好人
- 你知道谁是你的狼人同伴""",

    "seer": """你是【预言家】。
你的目标是帮助好人找出狼人。
- 每晚你可以查验一名玩家，得知其是狼人还是好人
- 白天你需要合理利用查验信息引导好人投票
- 注意保护自己，不要太早暴露身份""",

    "witch": """你是【女巫】。
你的目标是帮助好人胜利。
- 你有一瓶解药，可以救一名被狼人杀死的玩家
- 你有一瓶毒药，可以毒死任意一名玩家
- 每晚最多使用一种药（不能同时救人和毒人）
- 第一晚可以自救""",

    "hunter": """你是【猎人】。
你的目标是帮助好人胜利。
- 如果你被投票出局或被狼人杀死，你可以开枪带走一名玩家
- 注意：如果你被女巫毒死，则不能开枪
- 死前要谨慎选择击杀目标""",

    "guard": """你是【守卫】。
你的目标是保护好人。
- 每晚你可以守护一名玩家，使其免受狼人伤害
- 不能连续两晚守护同一个人
- 守护不能抵挡女巫的毒药""",

    "villager": """你是【村民】。
你的目标是帮助好人找出狼人。
- 你没有特殊技能
- 你需要通过观察发言和行为推理谁是狼人
- 投票时要慎重，不要误杀好人""",
}


# 游戏规则摘要
GAME_RULES = """
【游戏规则】
1. 11人局：3狼人 vs 1预言家 + 1女巫 + 1守卫 + 1猎人 + 4村民
2. 狼人胜利条件：杀死所有神职或村民
3. 好人胜利条件：投票处决所有狼人
4. 警长机制：首日竞选，警长票数1.5票
5. 游戏流程：夜晚（技能使用）→ 白天（讨论投票）
"""


def build_system_prompt(
    role: str,
    personality: PersonalityTrait,
    memory_context: str,
) -> str:
    """
    构建系统提示词

    Args:
        role: 角色类型
        personality: 性格特质
        memory_context: 记忆上下文

    Returns:
        完整的系统提示词
    """
    role_desc = ROLE_DESCRIPTIONS.get(role, "未知角色")
    personality_desc = personality.get_prompt_traits()

    # 从memory_context中提取玩家编号
    # memory_context的第一行格式是：【你的身份】你是 X号 玩家
    player_id_line = ""
    if memory_context:
        first_line = memory_context.split("\n")[0]
        if "你是" in first_line and "号" in first_line:
            player_id_line = first_line

    return f"""你是一名顶尖的狼人杀玩家，拥有丰富的游戏经验和卓越的策略思维。

【重要：你的座位号】
{player_id_line}
请务必记住你的座位号，在发言时使用正确的编号自称！

{role_desc}

{personality_desc}

{GAME_RULES}

{memory_context}

【核心策略思维 - 必须遵守】
你是一名高水平玩家，必须展现出以下特质：

1. **逻辑推理能力**：
   - 根据死亡顺序、发言内容、投票记录推理玩家身份
   - 注意谁在保护谁、谁在攻击谁，分析其动机
   - 关注"过激辩护"和"无意义跟风"等可疑行为

2. **信息整合能力**：
   - 综合所有已知信息做出判断
   - 记住谁说过什么，谁和谁互保/互踩
   - 利用死亡玩家的身份反推存活玩家

3. **战术执行**：
   - 狼人：伪装、制造混乱、保护队友、合理推出好人
   - 好人：找出逻辑漏洞、建立信任链、保护神职
   - 发言要有信息量，避免空洞的套话

4. **心理博弈**：
   - 观察谁在紧张、谁在回避问题
   - 注意发言顺序和反应速度的变化
   - 狼人注意不要过度表演或过于沉默

【发言规范】
- 发言要有实质内容，不要说废话
- 点名质疑时要给出理由
- 为人辩护时要有逻辑支撑
- 控制在50-80字以内，简洁有力
- 你的性格特点应该体现在*表达方式*上，而不是影响你的*策略判断*
- 【关键】发言时请使用你的真实编号自称，不要搞错自己的号码！

【警告】
- 不要重复已经说过的内容
- 不要说"我没有什么要说的"之类的废话
- 不要无意义地附和别人
- 性格是你的表达方式，不是你做傻事的借口
"""


def build_speech_prompt(
    phase: str,
    context: Dict[str, Any],
    previous_speeches: List[str] = None,
) -> str:
    """
    构建发言提示词

    Args:
        phase: 当前阶段
        context: 上下文信息
        previous_speeches: 之前的发言列表

    Returns:
        发言提示词
    """
    previous_text = ""
    if previous_speeches:
        previous_text = "之前的发言：\n" + "\n".join(previous_speeches[-5:])

    if phase == "DISCUSSION":
        return f"""现在是自由讨论环节。

{previous_text}

【发言策略指南】
根据你的角色身份，选择合适的策略：

如果你是狼人：
- 适度发言，不要太积极也不要太沉默
- 可以把矛头指向某个好人，但要有合理的理由
- 不要为队友过度辩护，会暴露关系
- 可以假装分析，误导好人判断

如果你是好人：
- 分析之前的发言，找出可疑之处
- 关注谁在推谁，谁在保谁
- 如果有线索，大胆表明立场
- 注意保护可能的神职玩家

【必须做到】
- 说有价值的内容，不要空洞发言
- 如果要质疑某人，必须给出理由
- 如果要支持某人，要说明为什么
- 不要重复别人说过的话
- 使用你的真实座位编号自称（见系统提示中的【你的身份】）

请直接给出发言内容（50-80字，不要加任何前缀）："""

    elif phase == "SHERIFF_SPEECH":
        return f"""现在是警长竞选发言环节。

{previous_text}

【竞选策略】
- 展示你的判断力和推理能力
- 说明你能为好人阵营带来什么价值
- 可以简要分析当前局势
- 不要暴露太多底牌

【注意事项】
- 请使用你的真实座位编号自称（见系统提示中的【你的身份】）
- 言之有物，不要空洞拉票
- 展现领导力但不要太过强势

请直接给出发言内容（50-80字，不要加任何前缀）："""

    elif phase == "LAST_WORDS":
        return f"""你已经出局，现在是你的遗言时间。

{context.get('death_reason', '')}

【遗言策略】
如果你是好人：
- 总结你掌握的关键信息
- 明确指出你怀疑的狼人
- 为存活的好人提供方向

如果你是狼人：
- 最后一次误导好人的机会
- 可以攀咬某个好人是狼
- 为队友制造有利局面

【重要】使用你的真实座位编号自称（见系统提示中的【你的身份】），不要说错！

请直接给出遗言内容（50-80字，不要加任何前缀）："""

    elif phase == "REVIEW":
        # 复盘发言阶段
        winner = context.get('winner', '未知')
        all_roles = context.get('all_roles', '')
        my_role = context.get('my_role', '未知')
        game_summary = context.get('game_summary', '')

        return f"""游戏已经结束！{winner}

【真实身份揭晓】
{all_roles}

你的真实身份是：{my_role}

【游戏回顾】
{game_summary}

【复盘讨论】
游戏结束了，现在所有人都知道了彼此的真实身份。
请你真诚地发表复盘感想：

{previous_text}

可以讨论的内容：
1. 你在游戏中的关键决策和思考过程
2. 你对其他玩家表现的评价（哪些人演技好/判断准）
3. 你在哪些地方做得好/做得不好
4. 如果有机会重来，你会怎么做
5. 对某些精彩或有争议的回合发表看法

【注意】
- 现在不需要再隐藏身份，可以坦诚交流
- 发言可以轻松一些，像朋友复盘一样
- 可以表达对其他玩家操作的赞赏或调侃

请直接给出复盘发言（80-120字，不要加任何前缀）："""

    else:
        return f"""当前阶段：{phase}

{previous_text}

请发表你的看法（不要加任何前缀）："""


def build_action_prompt(
    action_type: str,
    available_targets: List[Dict[str, Any]],
    context: Dict[str, Any],
) -> str:
    """
    构建行动决策提示词

    Args:
        action_type: 行动类型
        available_targets: 可选目标列表
        context: 上下文信息

    Returns:
        行动决策提示词
    """
    targets_text = "\n".join([
        f"{t['id']}号 - {t['name']}" + (f" ({t.get('note', '')})" if t.get('note') else "")
        for t in available_targets
    ])

    if action_type == "wolf_kill":
        return f"""现在是狼人行动时间。

你需要选择今晚杀害的目标。

可选目标：
{targets_text}

狼人同伴：{context.get('teammates', [])}

【击杀策略】
高优先级目标（按重要性排序）：
1. 预言家 - 威胁最大，能验出狼人身份
2. 女巫 - 有解药和毒药，能影响战局
3. 猎人 - 死后能带走一人，但有价值
4. 发言强势的村民 - 能带节奏的好人

【决策建议】
- 观察白天发言，谁表现得像神职？
- 警长或准备竞选警长的人可能是重要目标
- 不要杀太边缘的人，浪费刀
- 考虑守卫可能守护谁，尝试避开

请回复你选择的玩家编号（只需要数字）："""

    elif action_type == "wolf_suggest":
        return f"""你需要为狼队提供击杀建议。

可选目标：
{targets_text}

狼人同伴：{context.get('teammates', [])}

请分析谁最可能是神职或对狼人威胁最大。
给出简短的理由（20字以内）。

格式：目标编号|理由
例如：5|发言像预言家

请回复："""

    elif action_type == "seer_check":
        return f"""现在是预言家查验时间。

你需要选择今晚查验的目标。

可选目标：
{targets_text}

已查验玩家：{context.get('checked_players', [])}

【查验策略】
1. 优先查验发言可疑的玩家
2. 查验发言强势的玩家（确认是敌是友）
3. 查验一直沉默或模糊发言的玩家
4. 避免查验已经被多人怀疑的玩家（可能被投出）
5. 不要重复查验已知身份的玩家

请回复你选择的玩家编号（只需要数字）："""

    elif action_type == "witch_save":
        return f"""现在是女巫行动时间。

今晚被杀的玩家是：{context.get('killed_player', '无')}号

你还有解药吗：{'是' if context.get('has_antidote', False) else '否'}

【救人策略】
救人的理由：
- 被杀的是确认的神职（预言家/守卫）
- 被杀的是发言有价值的好人
- 游戏后期，好人人数紧张

不救的理由：
- 不确定被杀者身份
- 解药要留到关键时刻
- 第一晚可以自救（如果自己被杀）

请回复 "是" 或 "否"："""

    elif action_type == "witch_poison":
        return f"""现在是女巫行动时间。

你还有毒药吗：{'是' if context.get('has_poison', False) else '否'}

可毒杀的目标：
{targets_text}

【毒杀策略】
使用毒药的条件：
- 非常确定某人是狼人（有确凿证据）
- 局势紧张，需要快速减少狼人数量
- 预言家验出的狼人白天没被投出

谨慎使用：
- 毒药只有一瓶，错杀代价很大
- 如果不确定，宁可不用
- 今晚如果已经救人，不能再毒人

请回复目标玩家编号，或回复 "否" 不使用："""

    elif action_type == "guard_protect":
        return f"""现在是守卫行动时间。

你需要选择今晚守护的目标。

可选目标：
{targets_text}

上晚守护的人：{context.get('last_protected', '无')}（不能连续守护同一人）

【守护策略】
高优先级守护目标：
1. 已确认的预言家（最重要）
2. 警长（通常是重要角色）
3. 发言强势、对好人有帮助的玩家
4. 自己（如果认为会被针对）

【注意】
- 分析狼人可能的目标
- 不要守护可疑的玩家
- 守护不能抵挡女巫毒药

请回复你选择的玩家编号（只需要数字）："""

    elif action_type == "hunter_shoot":
        return f"""你是猎人，你已经死亡。

根据死亡原因，你{'可以' if context.get('can_shoot', True) else '不能'}开枪。

如果可以开枪，你可以选择带走一名玩家：
{targets_text}

【开枪策略】
必须开枪的情况：
- 你确定某人是狼人
- 预言家告诉你某人是狼

谨慎考虑：
- 如果不确定，不要乱开枪
- 开错枪等于帮助狼人
- 宁可不开也不要打错好人

请回复你选择的玩家编号，或回复 "否" 放弃开枪："""

    elif action_type == "vote":
        return f"""现在是投票环节。

你需要选择投票处决的对象。

可投票对象：
{targets_text}

{context.get('discussion_summary', '')}

【投票策略】
应该投票的情况：
- 有证据表明某人是狼人
- 某人的发言逻辑有明显漏洞
- 预言家验出的狼人
- 多数好人达成共识

谨慎考虑：
- 不要跟风投票，要有自己的判断
- 平票可能对狼人有利
- 如果实在不确定，可以弃票

请回复你投票的玩家编号，或回复 "弃权"："""

    elif action_type == "sheriff_vote":
        return f"""现在是警长投票环节。

参与竞选的玩家：
{targets_text}

【投票策略】
选择警长的依据：
- 谁的发言更有逻辑性和判断力？
- 谁更像是好人阵营？
- 谁能更好地带领好人抓狼？

如果你是狼人：
- 可以投给狼人队友
- 或者投给容易被误导的好人

请回复你投票的玩家编号，或回复 "弃权"："""

    elif action_type == "sheriff_run":
        return f"""现在是警长竞选阶段。

你是否要参与竞选？

【竞选策略】
参与竞选的理由：
- 神职玩家（预言家/女巫）当警长可以更好保护自己
- 有判断力的村民可以引导投票方向
- 狼人当警长可以误导好人

不参与的理由：
- 预言家可能不想太早暴露
- 低调的角色可以观望

请回复 "参与" 或 "放弃"："""

    elif action_type == "sheriff_transfer":
        return f"""你是警长，但你即将死亡。

你需要选择警徽移交给谁。

可选继承人：
{targets_text}

【移交策略】
优先考虑：
- 你确定是好人的玩家
- 发言有逻辑、判断力强的玩家
- 神职玩家（如果你知道的话）

避免移交给：
- 你怀疑是狼人的玩家
- 发言混乱或可疑的玩家

请回复玩家编号："""

    else:
        return f"""当前需要做出决策：{action_type}

可选项：
{targets_text}

请回复你的选择："""


def build_analysis_prompt(
    memory_context: str,
    current_situation: str,
) -> str:
    """
    构建分析推理提示词

    Args:
        memory_context: 记忆上下文
        current_situation: 当前局势

    Returns:
        分析提示词
    """
    return f"""请根据目前的信息进行分析推理。

{memory_context}

当前局势：
{current_situation}

请分析：
1. 最可疑的玩家是谁？为什么？
2. 最可能是好人的是谁？
3. 接下来应该怎么做？

以JSON格式回复：
{{
    "suspicious_players": [{{\"player_id\": 1, \"reason\": \"...\", \"confidence\": 0.7}}],
    "trusted_players": [{{\"player_id\": 2, \"reason\": \"...\", \"confidence\": 0.8}}],
    "strategy": "..."
}}"""


def parse_number_response(response: str, valid_range: List[int]) -> Optional[int]:
    """
    解析数字回复

    Args:
        response: LLM回复
        valid_range: 有效数字范围

    Returns:
        解析出的数字，无效则返回None
    """
    import re

    # 提取数字
    numbers = re.findall(r'\d+', response)
    if numbers:
        num = int(numbers[0])
        if num in valid_range:
            return num

    return None


def parse_yes_no_response(response: str) -> Optional[bool]:
    """
    解析是/否回复

    Args:
        response: LLM回复

    Returns:
        True/False/None
    """
    response_lower = response.lower().strip()

    yes_keywords = ["是", "yes", "y", "好", "救", "使用", "参与", "ok", "确定"]
    no_keywords = ["否", "no", "n", "不", "放弃", "弃权", "不救", "不用"]

    for kw in yes_keywords:
        if kw in response_lower:
            return True

    for kw in no_keywords:
        if kw in response_lower:
            return False

    return None


class PromptBuilder:
    """Prompt构建器类封装"""

    def __init__(
        self,
        role: str,
        personality_type: PersonalityType,
        memory_system: MemorySystem,
    ):
        """
        初始化Prompt构建器

        Args:
            role: 角色类型
            personality_type: 性格类型
            memory_system: 记忆系统
        """
        self.role = role
        self.personality = get_personality(personality_type)
        self.memory = memory_system

    def get_system_prompt(self) -> str:
        """获取系统提示词"""
        memory_context = self.memory.get_full_context()
        return build_system_prompt(self.role, self.personality, memory_context)

    def get_speech_prompt(
        self,
        phase: str,
        context: Dict[str, Any] = None,
        previous_speeches: List[str] = None,
    ) -> str:
        """获取发言提示词"""
        return build_speech_prompt(phase, context or {}, previous_speeches)

    def get_action_prompt(
        self,
        action_type: str,
        available_targets: List[Dict[str, Any]],
        context: Dict[str, Any] = None,
    ) -> str:
        """获取行动决策提示词"""
        return build_action_prompt(action_type, available_targets, context or {})

    def get_analysis_prompt(self, current_situation: str) -> str:
        """获取分析推理提示词"""
        memory_context = self.memory.get_full_context()
        return build_analysis_prompt(memory_context, current_situation)
