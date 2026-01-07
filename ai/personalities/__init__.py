# -*- coding: utf-8 -*-
"""
Personality module

Contains 10 AI personality definitions
"""
from ai.personalities.traits import (
    PersonalityTrait,
    PERSONALITIES,
    get_personality,
    get_all_personalities,
    get_personality_for_role,
    get_random_personality,
    get_personality_prompt,
)

__all__ = [
    "PersonalityTrait",
    "PERSONALITIES",
    "get_personality",
    "get_all_personalities",
    "get_personality_for_role",
    "get_random_personality",
    "get_personality_prompt",
]
