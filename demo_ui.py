#!/usr/bin/env python3
"""
UI演示脚本
展示狼人杀游戏的终端UI效果
"""
import asyncio
import sys
import os

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from rich.console import Console
from rich.panel import Panel
from rich.text import Text

from ui.terminal_ui import TerminalUI
from ui.spectator_mode import SpectatorMode, NightAction
from ui.components import VoteRecord
from models.player import Player
from models.enums import RoleType, PlayerType, PlayerStatus, Faction, PersonalityType


def create_demo_players() -> list:
    """创建演示用的玩家数据"""
    from models.roles import Werewolf, Seer, Witch, Guard, Hunter, Villager

    names = [
        "林逸风", "苏婉儿", "张铁柱", "王小明",
        "李雪琴", "陈大海", "赵云飞", "周芷若",
        "吴刚", "郑秋月", "刘备"
    ]

    roles = [
        RoleType.WEREWOLF, RoleType.WEREWOLF, RoleType.WEREWOLF,
        RoleType.SEER, RoleType.WITCH, RoleType.GUARD, RoleType.HUNTER,
        RoleType.VILLAGER, RoleType.VILLAGER, RoleType.VILLAGER, RoleType.VILLAGER
    ]

    personalities = list(PersonalityType)

    players = []
    for i, (name, role_type) in enumerate(zip(names, roles), 1):
        player = Player(
            player_id=i,
            name=name,
            player_type=PlayerType.AI if i != 5 else PlayerType.HUMAN,
            role_type=role_type,
            personality=personalities[i % len(personalities)],
        )

        # 模拟一些状态
        if i == 3:  # 3号死亡
            player.status = PlayerStatus.DEAD
            player.death_round = 1
        if i == 7:  # 7号是警长
            player.is_sheriff = True
            player.vote_weight = 1.5

        players.append(player)

    return players


async def demo_welcome(ui: TerminalUI):
    """演示欢迎界面"""
    ui.show_welcome()
    await ui.wait_for_key()


async def demo_role_reveal(ui: TerminalUI):
    """演示角色揭示"""
    ui.clear_screen()
    ui.show_role_reveal(
        role_type="witch",
        role_name="女   巫",
        faction="好人阵营",
        faction_color="green",
        extra_info="你拥有一瓶解药和一瓶毒药。\n解药可以救活被狼人杀死的人，毒药可以杀死任何人。",
    )
    await ui.wait_for_key()


async def demo_night_phase(ui: TerminalUI, players: list):
    """演示夜晚阶段"""
    ui.show_night_start(1)
    await asyncio.sleep(1)

    # 守卫信息
    ui.show_guard_info(None, "")
    await ui.wait_for_key()

    # 狼人信息
    wolves = [{"player_id": p.player_id, "name": p.name} for p in players if p.is_werewolf]
    ui.show_wolf_info(wolves)
    await ui.wait_for_key()

    # 女巫信息
    ui.show_witch_info(
        killed_id=8,
        killed_name="周芷若",
        has_save=True,
        has_poison=True,
    )
    await ui.wait_for_key()

    # 预言家查验结果
    ui.show_seer_result(
        target_id=2,
        target_name="苏婉儿",
        is_werewolf=True,
    )
    await ui.wait_for_key()


async def demo_day_phase(ui: TerminalUI, players: list):
    """演示白天阶段"""
    ui.show_day_start(1)
    await asyncio.sleep(1)

    # 死亡公告
    ui.show_death_announce([
        {"player_id": 8, "player_name": "周芷若", "death_reason": "被狼人杀害"},
    ])
    await ui.wait_for_key()

    # 显示玩家列表
    ui.set_players(players)
    ui.show_players_compact()

    # 显示发言
    ui.show_divider("发言环节")

    speeches = [
        (1, "林逸风", "昨晚我查验了2号苏婉儿，她是狼人！大家一定要相信我，我是真预言家！"),
        (2, "苏婉儿", "1号在栽赃我！我是好人，真正的预言家应该站出来说话。"),
        (4, "王小明", "我觉得1号的逻辑有问题，预言家不应该这么早跳。"),
    ]

    for player_id, name, content in speeches:
        await ui.show_speech(player_id, name, content, animated=True)
        await asyncio.sleep(0.5)

    await ui.wait_for_key()


async def demo_vote(ui: TerminalUI, players: list):
    """演示投票环节"""
    ui.clear_screen()
    ui.show_vote_header("投票环节", "请选择你要投票处决的玩家")

    # 候选人（只有存活的）
    alive_players = [p for p in players if p.is_alive]
    ui.show_candidates(alive_players)

    # 模拟投票
    ui.reset_vote_panel()
    ui.vote_panel.set_candidates(alive_players)

    votes = [
        (1, "林逸风", 2, "苏婉儿", 1.0),
        (2, "苏婉儿", 1, "林逸风", 1.0),
        (4, "王小明", 2, "苏婉儿", 1.0),
        (5, "李雪琴", 2, "苏婉儿", 1.0),
        (6, "陈大海", 1, "林逸风", 1.0),
        (7, "赵云飞", 2, "苏婉儿", 1.5),  # 警长
        (9, "吴刚", None, "", 1.0),  # 弃权
        (10, "郑秋月", 2, "苏婉儿", 1.0),
        (11, "刘备", 2, "苏婉儿", 1.0),
    ]

    ui.show_divider("投票进行中")

    for voter_id, voter_name, target_id, target_name, weight in votes:
        ui.show_vote(voter_id, voter_name, target_id, target_name, weight)
        ui.vote_panel.add_vote(VoteRecord(
            voter_id=voter_id,
            voter_name=voter_name,
            target_id=target_id,
            target_name=target_name,
            weight=weight,
        ))
        await asyncio.sleep(0.3)

    await asyncio.sleep(0.5)

    # 显示结果
    ui.show_vote_result(alive_players, executed_id=2)
    await ui.wait_for_key()


async def demo_spectator(ui: TerminalUI, players: list):
    """演示观战模式"""
    ui.clear_screen()

    spectator = SpectatorMode(ui.console)
    spectator.enable()

    await asyncio.sleep(1)

    # 显示所有玩家身份
    spectator.render_all_players(players)
    await ui.wait_for_key()

    # 显示阵营概览
    spectator.render_faction_summary(players)
    await ui.wait_for_key()

    # 夜晚行动总结
    spectator.render_night_summary(
        round_number=1,
        wolf_target={"player_id": 8, "name": "周芷若"},
        witch_save=False,
        witch_poison_target=None,
        guard_target={"player_id": 4, "name": "王小明"},
        actual_deaths=[{"player_id": 8, "name": "周芷若", "reason": "被狼人杀害"}],
    )
    await ui.wait_for_key()

    # 游戏分析
    spectator.render_game_analysis(players)
    await ui.wait_for_key()


async def demo_game_over(ui: TerminalUI):
    """演示游戏结束"""
    ui.show_game_over("好人阵营胜利", is_werewolf_win=False)

    stats = {
        "游戏回合": 5,
        "狼人击杀": 3,
        "投票出局": 4,
        "女巫毒杀": 1,
        "猎人带走": 1,
    }
    ui.show_game_summary(stats)
    await ui.wait_for_key()


async def main():
    """主演示流程"""
    console = Console()
    ui = TerminalUI()
    ui.set_human_player(5)  # 5号是人类玩家

    players = create_demo_players()

    console.print(Panel(
        Text.from_markup(
            "[bold]血月狼人杀 - UI演示[/bold]\n\n"
            "本演示将展示游戏的各个UI组件效果。\n"
            "按回车键继续浏览各个界面。"
        ),
        border_style="red",
    ))

    input("\n按回车键开始演示...")

    try:
        # 1. 欢迎界面
        await demo_welcome(ui)

        # 2. 角色揭示
        await demo_role_reveal(ui)

        # 3. 夜晚阶段
        await demo_night_phase(ui, players)

        # 4. 白天阶段
        await demo_day_phase(ui, players)

        # 5. 投票环节
        await demo_vote(ui, players)

        # 6. 观战模式
        await demo_spectator(ui, players)

        # 7. 游戏结束
        await demo_game_over(ui)

        console.print(Panel(
            "[bold green]演示完成！[/bold green]\n\n"
            "所有UI组件已展示完毕。",
            border_style="green",
        ))

    except KeyboardInterrupt:
        console.print("\n[yellow]演示已中断[/yellow]")


if __name__ == "__main__":
    asyncio.run(main())
