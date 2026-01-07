"""
终端输入处理模块
提供统一的用户输入处理接口
"""
from __future__ import annotations
from typing import Optional, List, Dict, Any, Callable, TypeVar, Generic
from dataclasses import dataclass
from enum import Enum
import asyncio

from rich.console import Console
from rich.prompt import Prompt, IntPrompt, Confirm
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from prompt_toolkit import prompt as pt_prompt
from prompt_toolkit.history import InMemoryHistory
from prompt_toolkit.auto_suggest import AutoSuggestFromHistory
from prompt_toolkit.validation import Validator, ValidationError


T = TypeVar('T')


class InputType(Enum):
    """输入类型"""
    TEXT = "text"              # 文本输入
    NUMBER = "number"          # 数字输入
    CHOICE = "choice"          # 选择输入
    CONFIRM = "confirm"        # 确认输入
    MULTI_CHOICE = "multi"     # 多选输入


@dataclass
class InputOption:
    """输入选项"""
    value: Any                 # 选项值
    label: str                 # 显示文本
    description: str = ""      # 描述
    enabled: bool = True       # 是否可选
    shortcut: str = ""         # 快捷键


class NumberRangeValidator(Validator):
    """数字范围验证器"""

    def __init__(self, min_val: int, max_val: int, allow_skip: bool = False):
        self.min_val = min_val
        self.max_val = max_val
        self.allow_skip = allow_skip

    def validate(self, document):
        text = document.text.strip()

        # 允许跳过
        if self.allow_skip and text.lower() in ['', 'skip', 's', '跳过']:
            return

        try:
            value = int(text)
            if value < self.min_val or value > self.max_val:
                raise ValidationError(
                    message=f"请输入 {self.min_val} 到 {self.max_val} 之间的数字",
                    cursor_position=0
                )
        except ValueError:
            raise ValidationError(
                message="请输入有效的数字",
                cursor_position=0
            )


class InputHandler:
    """
    终端输入处理器

    提供统一的用户输入接口，支持：
    - 文本输入
    - 数字输入（带范围验证）
    - 单选/多选
    - 确认对话框
    """

    def __init__(self, console: Optional[Console] = None):
        self.console = console or Console()
        self._history = InMemoryHistory()
        self._input_lock = asyncio.Lock()

    async def get_text_input(
        self,
        prompt_text: str,
        default: str = "",
        max_length: int = 500,
        allow_empty: bool = False,
        placeholder: str = "",
    ) -> str:
        """
        获取文本输入

        Args:
            prompt_text: 提示文本
            default: 默认值
            max_length: 最大长度
            allow_empty: 是否允许空输入
            placeholder: 占位符

        Returns:
            用户输入的文本
        """
        async with self._input_lock:
            while True:
                self.console.print(f"[cyan]{prompt_text}[/cyan]")

                try:
                    # 使用 prompt_toolkit 获取输入
                    result = await asyncio.get_event_loop().run_in_executor(
                        None,
                        lambda: pt_prompt(
                            "> ",
                            default=default,
                            history=self._history,
                            auto_suggest=AutoSuggestFromHistory(),
                        )
                    )

                    result = result.strip()

                    # 验证输入
                    if not result and not allow_empty:
                        self.console.print("[red]输入不能为空，请重新输入[/red]")
                        continue

                    if len(result) > max_length:
                        self.console.print(f"[red]输入过长，最多 {max_length} 个字符[/red]")
                        continue

                    return result

                except (KeyboardInterrupt, EOFError):
                    self.console.print("\n[yellow]已取消[/yellow]")
                    return default

    async def get_number_input(
        self,
        prompt_text: str,
        min_val: int = 1,
        max_val: int = 11,
        default: Optional[int] = None,
        allow_skip: bool = False,
    ) -> Optional[int]:
        """
        获取数字输入

        Args:
            prompt_text: 提示文本
            min_val: 最小值
            max_val: 最大值
            default: 默认值
            allow_skip: 是否允许跳过

        Returns:
            用户输入的数字，跳过时返回 None
        """
        async with self._input_lock:
            hint = f"[dim]({min_val}-{max_val}"
            if allow_skip:
                hint += "，输入空或'skip'跳过"
            hint += ")[/dim]"

            while True:
                self.console.print(f"[cyan]{prompt_text}[/cyan] {hint}")

                try:
                    result = await asyncio.get_event_loop().run_in_executor(
                        None,
                        lambda: pt_prompt(
                            "> ",
                            validator=NumberRangeValidator(min_val, max_val, allow_skip),
                        )
                    )

                    result = result.strip()

                    if allow_skip and result.lower() in ['', 'skip', 's', '跳过']:
                        return None

                    return int(result)

                except (KeyboardInterrupt, EOFError):
                    self.console.print("\n[yellow]已取消[/yellow]")
                    return default

    async def get_choice(
        self,
        prompt_text: str,
        options: List[InputOption],
        show_description: bool = True,
        columns: int = 1,
    ) -> Optional[Any]:
        """
        获取单选输入

        Args:
            prompt_text: 提示文本
            options: 选项列表
            show_description: 是否显示描述
            columns: 显示列数

        Returns:
            选中的选项值
        """
        async with self._input_lock:
            # 构建选项表格
            table = Table(show_header=False, box=None, padding=(0, 2))

            for _ in range(columns):
                table.add_column()

            # 过滤可用选项
            valid_options = [opt for opt in options if opt.enabled]

            # 显示选项
            rows = []
            current_row = []

            for i, opt in enumerate(options, 1):
                if opt.enabled:
                    if opt.shortcut:
                        text = f"[green]{opt.shortcut}[/green] [{i}] {opt.label}"
                    else:
                        text = f"[green][{i}][/green] {opt.label}"

                    if show_description and opt.description:
                        text += f" [dim]- {opt.description}[/dim]"
                else:
                    text = f"[dim strikethrough][{i}] {opt.label}[/dim strikethrough]"

                current_row.append(text)

                if len(current_row) >= columns:
                    rows.append(current_row)
                    current_row = []

            if current_row:
                while len(current_row) < columns:
                    current_row.append("")
                rows.append(current_row)

            for row in rows:
                table.add_row(*row)

            self.console.print(f"\n[cyan]{prompt_text}[/cyan]")
            self.console.print(table)

            # 构建快捷键映射
            shortcut_map = {}
            for i, opt in enumerate(options, 1):
                if opt.enabled and opt.shortcut:
                    shortcut_map[opt.shortcut.lower()] = i

            while True:
                try:
                    result = await asyncio.get_event_loop().run_in_executor(
                        None,
                        lambda: pt_prompt("> ")
                    )

                    result = result.strip().lower()

                    # 检查快捷键
                    if result in shortcut_map:
                        idx = shortcut_map[result] - 1
                        return options[idx].value

                    # 检查数字
                    try:
                        idx = int(result) - 1
                        if 0 <= idx < len(options):
                            if options[idx].enabled:
                                return options[idx].value
                            else:
                                self.console.print("[red]该选项不可用[/red]")
                                continue
                    except ValueError:
                        pass

                    self.console.print("[red]无效的选择，请重新输入[/red]")

                except (KeyboardInterrupt, EOFError):
                    self.console.print("\n[yellow]已取消[/yellow]")
                    return None

    async def get_multi_choice(
        self,
        prompt_text: str,
        options: List[InputOption],
        min_select: int = 1,
        max_select: int = -1,
    ) -> List[Any]:
        """
        获取多选输入

        Args:
            prompt_text: 提示文本
            options: 选项列表
            min_select: 最少选择数量
            max_select: 最多选择数量 (-1 表示无限制)

        Returns:
            选中的选项值列表
        """
        async with self._input_lock:
            selected = set()

            while True:
                # 显示选项
                self.console.print(f"\n[cyan]{prompt_text}[/cyan]")
                self.console.print(f"[dim](已选择 {len(selected)} 项，输入编号切换选择，输入'确认'或'done'完成)[/dim]")

                for i, opt in enumerate(options, 1):
                    if not opt.enabled:
                        status = "[dim]✗[/dim]"
                        text = f"[dim strikethrough]{opt.label}[/dim strikethrough]"
                    elif i in selected:
                        status = "[green]✓[/green]"
                        text = f"[green]{opt.label}[/green]"
                    else:
                        status = "[dim]○[/dim]"
                        text = opt.label

                    self.console.print(f"  {status} [{i}] {text}")

                try:
                    result = await asyncio.get_event_loop().run_in_executor(
                        None,
                        lambda: pt_prompt("> ")
                    )

                    result = result.strip().lower()

                    # 确认选择
                    if result in ['确认', 'done', 'd', '完成']:
                        if len(selected) < min_select:
                            self.console.print(f"[red]至少需要选择 {min_select} 项[/red]")
                            continue

                        return [options[i - 1].value for i in sorted(selected)]

                    # 全选
                    if result in ['all', 'a', '全选']:
                        for i, opt in enumerate(options, 1):
                            if opt.enabled:
                                selected.add(i)
                        continue

                    # 清空
                    if result in ['clear', 'c', '清空']:
                        selected.clear()
                        continue

                    # 切换选择
                    try:
                        idx = int(result)
                        if 1 <= idx <= len(options):
                            if not options[idx - 1].enabled:
                                self.console.print("[red]该选项不可用[/red]")
                                continue

                            if idx in selected:
                                selected.discard(idx)
                            else:
                                if max_select > 0 and len(selected) >= max_select:
                                    self.console.print(f"[red]最多只能选择 {max_select} 项[/red]")
                                    continue
                                selected.add(idx)
                        else:
                            self.console.print("[red]无效的编号[/red]")
                    except ValueError:
                        self.console.print("[red]请输入编号或命令[/red]")

                except (KeyboardInterrupt, EOFError):
                    self.console.print("\n[yellow]已取消[/yellow]")
                    return []

    async def confirm(
        self,
        prompt_text: str,
        default: bool = False,
    ) -> bool:
        """
        确认对话框

        Args:
            prompt_text: 提示文本
            default: 默认值

        Returns:
            用户确认结果
        """
        async with self._input_lock:
            hint = "[Y/n]" if default else "[y/N]"
            self.console.print(f"[cyan]{prompt_text}[/cyan] {hint}")

            try:
                result = await asyncio.get_event_loop().run_in_executor(
                    None,
                    lambda: pt_prompt("> ")
                )

                result = result.strip().lower()

                if result in ['y', 'yes', '是', '确认', '确定']:
                    return True
                elif result in ['n', 'no', '否', '取消']:
                    return False
                else:
                    return default

            except (KeyboardInterrupt, EOFError):
                self.console.print("\n[yellow]已取消[/yellow]")
                return False

    async def get_player_selection(
        self,
        prompt_text: str,
        players: List[Any],  # List[Player]
        exclude_ids: List[int] = None,
        allow_skip: bool = False,
    ) -> Optional[int]:
        """
        获取玩家选择

        Args:
            prompt_text: 提示文本
            players: 玩家列表
            exclude_ids: 排除的玩家ID
            allow_skip: 是否允许跳过

        Returns:
            选中的玩家ID
        """
        exclude_ids = exclude_ids or []

        options = []
        for p in players:
            enabled = p.player_id not in exclude_ids and p.is_alive
            status = ""
            if p.is_sheriff:
                status = " 👮警长"
            if not p.is_alive:
                status = " 💀已死亡"

            options.append(InputOption(
                value=p.player_id,
                label=f"{p.player_id}号{status}",
                enabled=enabled,
            ))

        if allow_skip:
            options.append(InputOption(
                value=None,
                label="跳过",
                shortcut="s",
            ))

        return await self.get_choice(prompt_text, options)

    async def get_speech_input(
        self,
        player_name: str,
        max_length: int = 500,
    ) -> str:
        """
        获取发言输入

        Args:
            player_name: 发言玩家名称
            max_length: 最大长度

        Returns:
            发言内容
        """
        self.console.print(Panel(
            f"[bold]轮到 {player_name} 发言[/bold]\n"
            f"[dim]输入你的发言内容（最多{max_length}字）[/dim]",
            title="发言",
            border_style="cyan",
        ))

        return await self.get_text_input(
            "请输入发言:",
            max_length=max_length,
            allow_empty=False,
        )

    async def get_vote_input(
        self,
        voters_name: str,
        candidates: List[Any],  # List[Player]
        allow_abstain: bool = True,
    ) -> Optional[int]:
        """
        获取投票输入

        Args:
            voters_name: 投票者名称
            candidates: 候选人列表
            allow_abstain: 是否允许弃权

        Returns:
            投票给的玩家ID，弃权返回 None
        """
        options = []
        for p in candidates:
            options.append(InputOption(
                value=p.player_id,
                label=f"{p.player_id}号",
            ))

        if allow_abstain:
            options.append(InputOption(
                value=None,
                label="弃权",
                shortcut="q",
            ))

        return await self.get_choice(
            "请选择你要投票的对象:",
            options,
        )

    def show_message(
        self,
        message: str,
        style: str = "info",
        title: str = "",
    ) -> None:
        """
        显示消息

        Args:
            message: 消息内容
            style: 消息风格 (info/success/warning/error)
            title: 标题
        """
        styles = {
            "info": ("cyan", "ℹ"),
            "success": ("green", "✓"),
            "warning": ("yellow", "⚠"),
            "error": ("red", "✗"),
        }

        color, icon = styles.get(style, styles["info"])

        if title:
            self.console.print(Panel(
                message,
                title=f"{icon} {title}",
                border_style=color,
            ))
        else:
            self.console.print(f"[{color}]{icon} {message}[/{color}]")

    async def wait_for_key(
        self,
        message: str = "按任意键继续...",
    ) -> None:
        """
        等待按键

        Args:
            message: 提示消息
        """
        self.console.print(f"[dim]{message}[/dim]")
        try:
            await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: pt_prompt("", default="")
            )
        except (KeyboardInterrupt, EOFError):
            pass


# 全局输入处理器实例
_input_handler: Optional[InputHandler] = None


def get_input_handler() -> InputHandler:
    """获取全局输入处理器"""
    global _input_handler
    if _input_handler is None:
        _input_handler = InputHandler()
    return _input_handler


def set_input_handler(handler: InputHandler) -> None:
    """设置全局输入处理器"""
    global _input_handler
    _input_handler = handler
