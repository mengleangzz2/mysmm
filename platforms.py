"""
platforms.py — Static service catalogue.

Each platform entry:
    name            Display name (includes emoji)
    emoji           Emoji used in platform selector
    services        Dict of service_key → service definition

Each service definition:
    name            Display name
    need_link       Requires a post/video URL
    need_username   Requires a @username
    need_comment    Requires comment text
    multi_comment   Each line = one comment (FB Comments style)
    reaction_types  Non-empty → show reaction picker before packages
    packages        List of (quantity, price_usd, display_label)
"""

from typing import Dict, List, Tuple, Any

# Type alias for a package tuple
Package = Tuple[int, float, str]


def _fb_reaction(name: str) -> Dict[str, Any]:
    """Factory — returns a standard FB reaction service with default packages."""
    return {
        "name": name,
        "need_link": True, "need_username": False,
        "need_comment": False, "multi_comment": False,
        "reaction_types": [],
        "packages": [
            (100,  0.30,  "100 Reactions"),
            (500,  1.50,  "500 Reactions"),
            (1000, 3.00,  "1K Reactions"),
            (5000, 15.00, "5K Reactions"),
        ],
    }


def _fb_story_reaction(name: str) -> Dict[str, Any]:
    """Factory — returns a FB Story reaction service with default packages."""
    return {
        "name": name,
        "need_link": True, "need_username": False,
        "need_comment": False, "multi_comment": False,
        "reaction_types": [],
        "packages": [
            (100,  0.30, "100 Reactions"),
            (500,  1.50, "500 Reactions"),
            (1000, 3.00, "1K Reactions"),
        ],
    }


PLATFORMS: Dict[str, Dict[str, Any]] = {

    # ── TikTok ─────────────────────────────────────────────────────────
    "tiktok": {
        "name": "🎵 TikTok", "emoji": "🎵",
        "services": {
            "tiktok_likes_kh": {
                "name": "🇰🇭 TikTok Likes ខ្មែរ",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (300,  1.00, "300–1K Likes + 1.3K Views"),
                    (1000, 2.00, "1K–4K Likes + 2.6K Views"),
                ],
            },
            "tiktok_likes": {
                "name": "💖 TikTok Likes",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (100,   0.03, "100 Likes"),
                    (200,   0.07, "200 Likes"),
                    (500,   0.17, "500 Likes"),
                    (1000,  0.35, "1K Likes"),
                    (2000,  0.70, "2K Likes"),
                    (5000,  1.75, "5K Likes"),
                    (10000, 3.50, "10K Likes"),
                    (20000, 7.00, "20K Likes"),
                ],
            },
            "tiktok_likes_views": {
                "name": "❤️ TikTok Likes + Views",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (1000,   0.25,  "1K Views + 100 Likes"),
                    (2000,   0.50,  "2K Views + 200 Likes"),
                    (5000,   1.20,  "5K Views + 500 Likes"),
                    (10000,  2.30,  "10K Views + 1K Likes"),
                    (20000,  4.50,  "20K Views + 2K Likes"),
                    (50000,  11.00, "50K Views + 5K Likes"),
                    (100000, 22.00, "100K Views + 10K Likes"),
                    (200000, 44.00, "200K Views + 20K Likes"),
                    (500000, 110.00,"500K Views + 50K Likes"),
                ],
            },
            "tiktok_views": {
                "name": "👀 TikTok Views",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (1000,    0.20,  "1K Views"),
                    (2000,    0.40,  "2K Views"),
                    (5000,    1.00,  "5K Views"),
                    (10000,   2.00,  "10K Views"),
                    (20000,   4.00,  "20K Views"),
                    (50000,   10.00, "50K Views"),
                    (100000,  20.00, "100K Views"),
                    (200000,  40.00, "200K Views"),
                    (500000,  100.00,"500K Views"),
                    (1000000, 200.00,"1M Views"),
                ],
            },
            "tiktok_saves": {
                "name": "🔖 TikTok Saves",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (100,   0.50,  "100 Saves"),
                    (200,   1.00,  "200 Saves"),
                    (500,   2.50,  "500 Saves"),
                    (1000,  5.00,  "1K Saves"),
                    (2000,  10.00, "2K Saves"),
                    (5000,  25.00, "5K Saves"),
                    (10000, 50.00, "10K Saves"),
                ],
            },
            "tiktok_shares": {
                "name": "🔄 TikTok Shares",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (100,   0.60,  "100 Shares"),
                    (200,   1.20,  "200 Shares"),
                    (500,   3.00,  "500 Shares"),
                    (1000,  6.00,  "1K Shares"),
                    (2000,  12.00, "2K Shares"),
                    (5000,  30.00, "5K Shares"),
                    (10000, 60.00, "10K Shares"),
                ],
            },
            "tiktok_followers": {
                "name": "👥 TikTok Followers",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (100,   0.80,  "100 Followers"),
                    (200,   1.60,  "200 Followers"),
                    (500,   4.00,  "500 Followers"),
                    (1000,  8.00,  "1K Followers"),
                    (2000,  16.00, "2K Followers"),
                    (5000,  40.00, "5K Followers"),
                    (10000, 80.00, "10K Followers"),
                ],
            },
            "tiktok_story_likes": {
                "name": "📲 TikTok Story Likes",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (100,  0.40,  "100 Likes"),
                    (200,  0.80,  "200 Likes"),
                    (500,  2.00,  "500 Likes"),
                    (1000, 4.00,  "1K Likes"),
                    (2000, 8.00,  "2K Likes"),
                    (5000, 20.00, "5K Likes"),
                ],
            },
            "tiktok_comments": {
                "name": "💬 TikTok Comments",
                "need_link": True, "need_username": True,  # needs both URL + username
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (10,  0.50,  "10 Comments"),
                    (20,  1.00,  "20 Comments"),
                    (50,  2.50,  "50 Comments"),
                    (100, 5.00,  "100 Comments"),
                    (200, 10.00, "200 Comments"),
                    (500, 25.00, "500 Comments"),
                ],
            },
        },
    },

    # ── Facebook ───────────────────────────────────────────────────────
    "facebook": {
        "name": "📘 Facebook", "emoji": "📘",
        "services": {
            "fb_page_followers": {
                "name": "📄 FB Page Followers",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (100,   0.50,  "100 Followers"),
                    (500,   2.50,  "500 Followers"),
                    (1000,  5.00,  "1K Followers"),
                    (5000,  25.00, "5K Followers"),
                    (10000, 50.00, "10K Followers"),
                ],
            },
            "fb_profile_followers": {
                "name": "👤 FB Profile Followers",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (100,  0.50, "100 Followers"),
                    (500,  2.50, "500 Followers"),
                    (1000, 5.00, "1K Followers"),
                ],
            },
            "fb_story_reactions_like":  _fb_story_reaction("👍 Story Like Reactions"),
            "fb_story_reactions_love":  _fb_story_reaction("🥰 Story Love Reactions"),
            "fb_story_reactions_haha":  _fb_story_reaction("😂 Story Haha Reactions"),
            "fb_story_reactions_care":  _fb_story_reaction("🤗 Story Care Reactions"),
            "fb_story_reactions_sad":   _fb_story_reaction("😢 Story Sad Reactions"),
            "fb_story_reactions_wow":   _fb_story_reaction("😮 Story Wow Reactions"),
            "fb_story_reactions_angry": _fb_story_reaction("😡 Story Angry Reactions"),
            "fb_shares": {
                "name": "🔁 FB Shares",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (10,  0.50,  "10 Shares"),
                    (50,  2.50,  "50 Shares"),
                    (100, 5.00,  "100 Shares"),
                    (500, 25.00, "500 Shares"),
                ],
            },
            "fb_live_views": {
                "name": "📡 FB Live Views",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (100,  0.30,  "100 Views"),
                    (500,  1.50,  "500 Views"),
                    (1000, 3.00,  "1K Views"),
                    (5000, 15.00, "5K Views"),
                ],
            },
            "fb_story_views": {
                "name": "📖 FB Story Views",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (100,  0.20,  "100 Views"),
                    (500,  1.00,  "500 Views"),
                    (1000, 2.00,  "1K Views"),
                    (5000, 10.00, "5K Views"),
                ],
            },
            "fb_video_views": {
                "name": "🎬 FB Video Views",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (1000,  0.50,  "1K Views"),
                    (5000,  2.50,  "5K Views"),
                    (10000, 5.00,  "10K Views"),
                    (50000, 25.00, "50K Views"),
                ],
            },
            # Individual reaction types (split from old single fb_reactions)
            "fb_reactions_like":  _fb_reaction("👍 FB Like Reactions"),
            "fb_reactions_love":  _fb_reaction("🥰 FB Love Reactions"),
            "fb_reactions_haha":  _fb_reaction("😂 FB Haha Reactions"),
            "fb_reactions_care":  _fb_reaction("🤗 FB Care Reactions"),
            "fb_reactions_sad":   _fb_reaction("😢 FB Sad Reactions"),
            "fb_reactions_wow":   _fb_reaction("😮 FB Wow Reactions"),
            "fb_reactions_angry": _fb_reaction("😡 FB Angry Reactions"),
            "fb_comments": {
                "name": "💬 FB Comments",
                "need_link": True, "need_username": False,
                "need_comment": True, "multi_comment": True,  # one comment per line
                "reaction_types": [],
                "packages": [
                    (10,  0.50,  "10 Comments"),
                    (50,  2.50,  "50 Comments"),
                    (100, 5.00,  "100 Comments"),
                    (500, 25.00, "500 Comments"),
                ],
            },
        },
    },

    # ── Telegram ───────────────────────────────────────────────────────
    "telegram": {
        "name": "✈️ Telegram", "emoji": "✈️",
        "services": {
            "tg_members": {
                "name": "👥 TG Members",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (100,  1.00,  "100 Members"),
                    (500,  5.00,  "500 Members"),
                    (1000, 10.00, "1K Members"),
                    (5000, 50.00, "5K Members"),
                ],
            },
            "tg_views": {
                "name": "👁️ TG Views",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (1000,  0.50, "1K Views"),
                    (5000,  2.50, "5K Views"),
                    (10000, 5.00, "10K Views"),
                ],
            },
            "tg_mix_positive": {
                "name": "😊 Mix Positive",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (100, 1.00, "100 Mix+"),
                    (500, 5.00, "500 Mix+"),
                ],
            },
            "tg_mix_negative": {
                "name": "😤 Mix Negative",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (100, 1.00, "100 Mix-"),
                    (500, 5.00, "500 Mix-"),
                ],
            },
        },
    },

    # ── Instagram ──────────────────────────────────────────────────────
    "instagram": {
        "name": "📸 Instagram", "emoji": "📸",
        "services": {
            "ig_followers": {
                "name": "👥 IG Followers",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (100,  1.00,  "100 Followers"),
                    (500,  5.00,  "500 Followers"),
                    (1000, 10.00, "1K Followers"),
                    (5000, 50.00, "5K Followers"),
                ],
            },
            "ig_views": {
                "name": "👁️ IG Views",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (1000,  0.50, "1K Views"),
                    (5000,  2.50, "5K Views"),
                    (10000, 5.00, "10K Views"),
                ],
            },
            "ig_likes": {
                "name": "❤️ IG Likes",
                "need_link": True, "need_username": False,
                "need_comment": False, "multi_comment": False,
                "reaction_types": [],
                "packages": [
                    (100,  0.30, "100 Likes"),
                    (500,  1.50, "500 Likes"),
                    (1000, 3.00, "1K Likes"),
                ],
            },
        },
    },
}


# Assign FB reaction services (function is defined at top of file)
_FB_REACTION_KEYS = [
    ("fb_reactions_like",  "👍 FB Like Reactions"),
    ("fb_reactions_love",  "🥰 FB Love Reactions"),
    ("fb_reactions_haha",  "😂 FB Haha Reactions"),
    ("fb_reactions_care",  "🤗 FB Care Reactions"),
    ("fb_reactions_sad",   "😢 FB Sad Reactions"),
    ("fb_reactions_wow",   "😮 FB Wow Reactions"),
    ("fb_reactions_angry", "😡 FB Angry Reactions"),
]
for _key, _name in _FB_REACTION_KEYS:
    PLATFORMS["facebook"]["services"][_key] = _fb_reaction(_name)