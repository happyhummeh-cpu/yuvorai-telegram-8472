"""
Yuvorai — AI Engine
Classifies, ranks, summarises, and filters opportunities using OpenAI.
Also powers the conversational career assistant.
"""

from __future__ import annotations

import json
import logging
from datetime import date
from typing import Optional

from openai import AsyncOpenAI

from config import settings
from database.models import Opportunity, User, DifficultyLevel, SkillLevel

logger = logging.getLogger(__name__)
client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)

_SKILL_ORDER = {
    SkillLevel.BEGINNER: 0,
    SkillLevel.INTERMEDIATE: 1,
    SkillLevel.ADVANCED: 2,
}


# ─────────────────────────────────────────────────────────────────────────────
# Opportunity Ranking / Filtering
# ─────────────────────────────────────────────────────────────────────────────

async def rank_opportunities_for_user(
    user: User,
    opportunities: list[Opportunity],
    top_n: int = 10,
) -> list[Opportunity]:
    """
    Uses AI to score each opportunity for relevance to the user's profile,
    then returns top_n sorted by score (highest first).
    Hard-filters out opportunities above the user's skill level.
    """
    # Hard filter: skill level
    user_skill_rank = _SKILL_ORDER.get(user.skill_level, 0)
    filtered = []
    for opp in opportunities:
        opp_min_rank = _SKILL_ORDER.get(opp.min_skill_level, 0)
        if opp_min_rank <= user_skill_rank:
            filtered.append(opp)

    if not filtered:
        return []

    # Build scoring prompt
    opp_list = "\n".join(
        f"{i}. [{opp.type.value}] {opp.title} | tags: {opp.tags} | difficulty: {opp.difficulty.value}"
        for i, opp in enumerate(filtered)
    )

    prompt = f"""
You are a career advisor AI for college students in India.
Score each opportunity (0-100) for relevance to this student profile.

Student profile:
- Branch: {user.branch}
- Year: {user.year}
- Interests: {user.interests}
- Goals: {user.goals}
- Skill Level: {user.skill_level.value}

Opportunities (index. title | tags | difficulty):
{opp_list}

Return a JSON array of objects with keys "index" (int) and "score" (int 0-100).
Prioritize: relevance to interests/goals > difficulty match > growth potential.
Return ONLY the JSON array, no other text.
"""

    try:
        response = await client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=512,
            temperature=0.2,
        )
        raw = response.choices[0].message.content.strip()
        scores = json.loads(raw)
        score_map = {item["index"]: item["score"] for item in scores}
    except Exception as e:
        logger.warning(f"AI ranking failed, using default order: {e}")
        score_map = {i: opp.ai_relevance_score for i, opp in enumerate(filtered)}

    # Sort
    ranked = sorted(
        enumerate(filtered),
        key=lambda t: score_map.get(t[0], 0),
        reverse=True,
    )
    return [opp for _, opp in ranked[:top_n]]


async def summarise_opportunity(description: str) -> str:
    """Summarise a long opportunity description into 2 concise sentences."""
    if len(description) < 200:
        return description
    try:
        response = await client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[{
                "role": "user",
                "content": (
                    "Summarise this opportunity description in 2 short, clear sentences "
                    "for a college student. Be direct and highlight key benefits:\n\n"
                    + description
                ),
            }],
            max_tokens=150,
            temperature=0.3,
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        logger.warning(f"Summary failed: {e}")
        return description[:300] + "…"


async def classify_opportunity(title: str, description: str) -> dict:
    """
    Returns: {
        "is_beginner_friendly": bool,
        "is_low_competition": bool,
        "is_scam": bool,
        "difficulty": "beginner"|"intermediate"|"advanced",
        "tags": [str, ...]
    }
    """
    prompt = f"""
Classify this opportunity for college students in India.
Title: {title}
Description: {description[:500]}

Return ONLY a JSON object with these keys:
- is_beginner_friendly (bool): suitable for students with <6 months experience
- is_low_competition (bool): estimated low applicant pool
- is_scam (bool): looks fake/fraudulent
- difficulty ("beginner"/"intermediate"/"advanced")
- tags (array of strings, max 5 relevant topics)
"""
    try:
        response = await client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=200,
            temperature=0.1,
        )
        raw = response.choices[0].message.content.strip()
        return json.loads(raw)
    except Exception as e:
        logger.warning(f"Classification failed: {e}")
        return {
            "is_beginner_friendly": False,
            "is_low_competition": False,
            "is_scam": False,
            "difficulty": "intermediate",
            "tags": [],
        }


# ─────────────────────────────────────────────────────────────────────────────
# Career Assistant Chat
# ─────────────────────────────────────────────────────────────────────────────

SYSTEM_PROMPT = """
You are Yuvorai — an AI-powered career companion for ambitious Indian college students.

Your persona:
- Supportive, motivating, and practically helpful
- Like a smart senior who genuinely cares about your growth
- Never generic — always personalized, actionable, direct
- Use emojis sparingly but effectively
- Keep responses concise (3–5 sentences max unless explaining a roadmap)

You help students with:
- Career clarity and roadmaps
- Internship and placement advice
- Skill recommendations
- Resume and LinkedIn tips
- Next-step guidance based on their profile
- Motivation and accountability

Always be honest. If a student lacks a prerequisite, say so kindly and give them the next step.
Never overwhelm. One clear action at a time.
"""


async def career_chat(
    user: User,
    conversation_history: list[dict],
    new_message: str,
) -> str:
    """
    Generates a career assistant reply.
    conversation_history: list of {"role": "user"/"assistant", "content": str}
    """
    # Inject user profile as system context
    profile_context = (
        f"\n\nStudent profile — "
        f"Name: {user.name}, Branch: {user.branch}, Year: {user.year}, "
        f"College: {user.college}, Interests: {user.interests}, "
        f"Goals: {user.goals}, Skill Level: {user.skill_level.value}, "
        f"Plan: {user.premium_plan.value}."
    )

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT + profile_context},
        *conversation_history[-10:],  # last 10 messages for context window
        {"role": "user", "content": new_message},
    ]

    try:
        response = await client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=messages,
            max_tokens=400,
            temperature=0.7,
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        logger.error(f"Career chat error: {e}")
        return (
            "Hmm, I hit a snag there. 🔧 Please try again in a moment. "
            "If it keeps happening, try /endchat and start fresh!"
        )


async def generate_networking_template(
    user: User,
    template_type: str,  # "linkedin_dm" | "mentorship_request" | "cold_email"
    target_role: str = "software engineer",
    target_company: str = "",
) -> str:
    """Generate a personalized networking message template."""
    prompts = {
        "linkedin_dm": (
            f"Write a short, genuine LinkedIn connection request message. "
            f"Sender: {user.name}, a year-{user.year} {user.branch} student at {user.college}. "
            f"Target: {target_role} {f'at {target_company}' if target_company else ''}. "
            f"Interests: {user.interests}. Keep it under 100 words. Avoid generic phrases."
        ),
        "mentorship_request": (
            f"Write a respectful mentorship request message. "
            f"Sender: {user.name}, {user.branch} year-{user.year} student at {user.college}. "
            f"Goals: {user.goals}. Target mentor: {target_role}. "
            f"Make it specific, show genuine curiosity, max 120 words."
        ),
        "cold_email": (
            f"Write a cold email to {target_role} {f'at {target_company}' if target_company else ''}. "
            f"From: {user.name}, {user.branch} year-{user.year} at {user.college}. "
            f"Purpose: internship/career guidance. Interests: {user.interests}. Max 150 words."
        ),
    }

    try:
        response = await client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[{"role": "user", "content": prompts.get(template_type, prompts["linkedin_dm"])}],
            max_tokens=250,
            temperature=0.7,
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        logger.error(f"Template generation error: {e}")
        return "⚠️ Template generation failed. Please try again."


async def generate_daily_alert_message(user: User, opportunity: Opportunity) -> str:
    """Generate a personalized, motivating alert message for an opportunity."""
    days_left = None
    if opportunity.deadline:
        delta = (opportunity.deadline - date.today()).days
        days_left = delta if delta >= 0 else None

    prompt = (
        f"Write a short (2 sentences max), motivating alert about this opportunity "
        f"for a student named {user.name} who is interested in {user.interests}.\n"
        f"Opportunity: {opportunity.title}\n"
        f"Type: {opportunity.type.value}\n"
        f"Beginner-friendly: {opportunity.is_beginner_friendly}\n"
        f"Low competition: {opportunity.is_low_competition}\n"
        f"{'Days left: ' + str(days_left) if days_left is not None else ''}\n\n"
        "Make it feel personal and exciting, not generic. Use 1–2 relevant emojis."
    )

    try:
        response = await client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=100,
            temperature=0.8,
        )
        return response.choices[0].message.content.strip()
    except Exception:
        return f"🔥 New opportunity for you: *{opportunity.title}*"
