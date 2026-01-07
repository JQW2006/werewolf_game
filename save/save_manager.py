"""
存档管理器
管理游戏存档的保存和读取
"""
from __future__ import annotations
import os
import json
from pathlib import Path
from typing import Dict, List, Optional, Any, TYPE_CHECKING
from datetime import datetime
import logging

from config.settings import SAVES_DIR, REPLAYS_DIR

if TYPE_CHECKING:
    from core.game_engine import GameEngine
    from core.game_record import GameRecord

logger = logging.getLogger(__name__)


class SaveManager:
    """
    存档管理器

    功能：
    - 保存游戏进度
    - 读取游戏存档
    - 管理存档文件
    - 保存游戏记录（用于复盘）
    """

    def __init__(self, saves_dir: Optional[Path] = None, replays_dir: Optional[Path] = None):
        self.saves_dir = saves_dir or SAVES_DIR
        self.replays_dir = replays_dir or REPLAYS_DIR

        # 确保目录存在
        self.saves_dir.mkdir(parents=True, exist_ok=True)
        self.replays_dir.mkdir(parents=True, exist_ok=True)

    def save_game(self, engine: "GameEngine", filename: Optional[str] = None) -> str:
        """
        保存游戏进度

        Args:
            engine: 游戏引擎实例
            filename: 存档文件名（可选）

        Returns:
            存档文件路径
        """
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"save_{engine.game_id}_{timestamp}.json"

        filepath = self.saves_dir / filename

        # 获取游戏数据
        data = engine.to_dict()
        data["save_time"] = datetime.now().isoformat()
        data["save_version"] = "1.0"

        # 写入文件
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        logger.info(f"游戏已保存到: {filepath}")
        return str(filepath)

    def load_game(self, filepath: str) -> Optional["GameEngine"]:
        """
        读取游戏存档

        Args:
            filepath: 存档文件路径

        Returns:
            游戏引擎实例
        """
        from core.game_engine import GameEngine

        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)

            engine = GameEngine.from_dict(data)
            logger.info(f"游戏已从 {filepath} 加载")
            return engine
        except Exception as e:
            logger.error(f"加载存档失败: {e}")
            return None

    def list_saves(self) -> List[Dict[str, Any]]:
        """
        列出所有存档

        Returns:
            存档信息列表
        """
        saves = []

        for file in self.saves_dir.glob("*.json"):
            try:
                with open(file, 'r', encoding='utf-8') as f:
                    data = json.load(f)

                saves.append({
                    "filename": file.name,
                    "filepath": str(file),
                    "game_id": data.get("game_id", "未知"),
                    "save_time": data.get("save_time", "未知"),
                    "round_number": data.get("state_machine", {}).get("round_number", 0),
                })
            except Exception as e:
                logger.warning(f"读取存档信息失败 {file}: {e}")

        # 按保存时间排序
        saves.sort(key=lambda x: x.get("save_time", ""), reverse=True)
        return saves

    def delete_save(self, filename: str) -> bool:
        """
        删除存档

        Args:
            filename: 存档文件名

        Returns:
            是否删除成功
        """
        filepath = self.saves_dir / filename

        try:
            if filepath.exists():
                filepath.unlink()
                logger.info(f"已删除存档: {filepath}")
                return True
            return False
        except Exception as e:
            logger.error(f"删除存档失败: {e}")
            return False

    # ========== 复盘记录管理 ==========

    def save_replay(self, record: "GameRecord", filename: Optional[str] = None) -> str:
        """
        保存游戏记录（用于复盘）

        Args:
            record: 游戏记录实例
            filename: 文件名（可选）

        Returns:
            文件路径
        """
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"replay_{record.game_id}_{timestamp}.json"

        filepath = self.replays_dir / filename

        # 写入文件
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(record.to_json())

        logger.info(f"复盘记录已保存到: {filepath}")
        return str(filepath)

    def load_replay(self, filepath: str) -> Optional["GameRecord"]:
        """
        加载复盘记录

        Args:
            filepath: 文件路径

        Returns:
            游戏记录实例
        """
        from core.game_record import GameRecord

        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                content = f.read()

            record = GameRecord.from_json(content)
            logger.info(f"复盘记录已从 {filepath} 加载")
            return record
        except Exception as e:
            logger.error(f"加载复盘记录失败: {e}")
            return None

    def list_replays(self) -> List[Dict[str, Any]]:
        """
        列出所有复盘记录

        Returns:
            复盘记录信息列表
        """
        replays = []

        for file in self.replays_dir.glob("*.json"):
            try:
                with open(file, 'r', encoding='utf-8') as f:
                    data = json.load(f)

                replays.append({
                    "filename": file.name,
                    "filepath": str(file),
                    "game_id": data.get("game_id", "未知"),
                    "winner": data.get("winner", "未知"),
                    "start_time": data.get("start_time", "未知"),
                    "end_time": data.get("end_time", "未知"),
                })
            except Exception as e:
                logger.warning(f"读取复盘记录信息失败 {file}: {e}")

        # 按开始时间排序
        replays.sort(key=lambda x: x.get("start_time", ""), reverse=True)
        return replays

    def delete_replay(self, filename: str) -> bool:
        """
        删除复盘记录

        Args:
            filename: 文件名

        Returns:
            是否删除成功
        """
        filepath = self.replays_dir / filename

        try:
            if filepath.exists():
                filepath.unlink()
                logger.info(f"已删除复盘记录: {filepath}")
                return True
            return False
        except Exception as e:
            logger.error(f"删除复盘记录失败: {e}")
            return False

    def get_storage_info(self) -> Dict[str, Any]:
        """
        获取存储信息

        Returns:
            存储信息字典
        """
        saves_count = len(list(self.saves_dir.glob("*.json")))
        replays_count = len(list(self.replays_dir.glob("*.json")))

        # 计算总大小
        saves_size = sum(f.stat().st_size for f in self.saves_dir.glob("*.json"))
        replays_size = sum(f.stat().st_size for f in self.replays_dir.glob("*.json"))

        return {
            "saves_count": saves_count,
            "replays_count": replays_count,
            "saves_size_mb": saves_size / (1024 * 1024),
            "replays_size_mb": replays_size / (1024 * 1024),
            "saves_dir": str(self.saves_dir),
            "replays_dir": str(self.replays_dir),
        }
