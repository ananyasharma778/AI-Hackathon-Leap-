from typing import Dict, List, Tuple
import re
from app.models import StudentProfile
from app.country_data import COUNTRY_DB

ALL_COUNTRIES = list(COUNTRY_DB.keys())

# Map form career goal labels → scoring keys
CAREER_GOAL_MAP = {
    "Tech / Engineering": "Corporate job at MNC",
    "Finance / Banking": "Corporate job at MNC",
    "Business / Management": "Corporate job at MNC",
    "Healthcare / Medicine": "Research/Academia",
    "Research / Academia": "Research/Academia",
    "Government / Policy": "Government/Policy",
    "Startup / Entrepreneurship": "Startup/Entrepreneurship",
    "Creative / Arts / Media": "Corporate job at MNC",
    "Not yet decided": "Not yet decided",
}

# Budget band upper limits in INR Lakhs
BUDGET_UPPER = {
    "Up to ₹20L": 20,
    "₹20-30L": 30,
    "₹30-40L": 40,
    "₹40-60L": 60,
    "₹60-80L": 80,
    "₹80L+": 200,
}


def parse_budget_upper(budget: str) -> float:
    """Return upper limit of budget band in INR Lakhs."""
    for key, val in BUDGET_UPPER.items():
        if key in budget or budget in key:
            return float(val)
    # Try to parse from string like "₹40-60L"
    nums = re.findall(r'\d+', budget)
    if nums:
        return float(max(int(n) for n in nums))
    return 60.0  # default


def parse_cgpa_to_pct(cgpa: str) -> float:
    """Convert CGPA string to percentage."""
    if not cgpa:
        return 65.0
    cgpa = cgpa.strip().replace('%', '')
    # Band like "7.0-7.9"
    if '-' in cgpa:
        parts = cgpa.split('-')
        try:
            vals = [float(p.strip()) for p in parts]
            mid = sum(vals) / len(vals)
            if mid <= 10:
                return mid * 10
            return mid
        except:
            pass
    # Single value
    try:
        val = float(cgpa)
        if val <= 10:
            return val * 10
        return val
    except:
        return 65.0


def parse_backlogs(backlogs: str) -> int:
    """Return numeric backlog count."""
    if not backlogs or backlogs.lower() in ['none', '0', 'no backlogs']:
        return 0
    if '1-2' in backlogs or '1\u20132' in backlogs:
        return 2
    if '3-5' in backlogs or '3\u20135' in backlogs:
        return 5
    if 'more' in backlogs.lower():
        return 8
    nums = re.findall(r'\d+', backlogs)
    if nums:
        return int(nums[-1])
    return 0


def parse_gap_years(gap: str) -> int:
    if not gap or gap.lower() in ['none', '0']:
        return 0
    if '1' in gap and '2' not in gap:
        return 1
    if '2' in gap:
        return 2
    if 'more' in gap.lower():
        return 3
    nums = re.findall(r'\d+', gap)
    return int(nums[0]) if nums else 0


def parse_ielts_score(score: str) -> float:
    """Extract numeric IELTS score from test_score string."""
    if not score:
        return 0.0
    # Handle "6.5-7.0"
    if '-' in score:
        parts = score.split('-')
        try:
            return float(parts[0].strip())
        except:
            pass
    nums = re.findall(r'\d+\.?\d*', score)
    if nums:
        return float(nums[0])
    return 0.0


def parse_intake_month(intake: str) -> int:
    """Extract month number from intake string like 'Sep 2026'."""
    month_map = {
        'jan': 1, 'feb': 2, 'mar': 3, 'apr': 4, 'may': 5, 'jun': 6,
        'jul': 7, 'aug': 8, 'sep': 9, 'oct': 10, 'nov': 11, 'dec': 12
    }
    if not intake:
        return 9  # default Sept
    lower = intake.lower()
    for key, val in month_map.items():
        if key in lower:
            return val
    return 9


def phase1_eliminate(profile: StudentProfile) -> List[str]:
    """Return list of countries that pass Phase 1 hard elimination."""
    budget_upper = parse_budget_upper(profile.budget or "₹60-80L")
    cgpa_pct = parse_cgpa_to_pct(profile.cgpa or "65")
    backlogs = parse_backlogs(profile.backlogs or "None")
    gap_yrs = parse_gap_years(profile.gap_years or "None")
    course = profile.course_pref or "Other Masters"
    exp_type = profile.exp_type or ""

    eligible = []
    for country, data in COUNTRY_DB.items():
        s = data["scoring"]
        eliminated = False

        # Rule 1: Budget impossibility — cost > budget upper by > 40%
        if s["total_1yr_cost_avg_inr"] > budget_upper * 1.4:
            eliminated = True

        # Rule 2: CGPA below the country's minimum threshold (hard cutoff)
        if cgpa_pct < s["cgpa_min_pct"]:
            eliminated = True

        # Rule 3: Backlogs exceed the country's hard limit
        if backlogs > s["backlogs_allowed"]:
            eliminated = True

        # Rule 4: Fresher + MBA + country strictly requires work exp
        if (course == "MBA" and
                exp_type.lower() == "fresher" and
                "3-5 years" in data.get("work_exp_mba", "").lower()):
            eliminated = True

        # Rule 5: Gap years exceed country limit by more than 2
        if gap_yrs > (s["gap_years_allowed"] + 2):
            eliminated = True

        if not eliminated:
            eligible.append(country)

    return eligible


def phase2_score(profile: StudentProfile, eligible_countries: List[str]) -> Dict[str, float]:
    """Return scores for all eligible countries."""
    budget_upper = parse_budget_upper(profile.budget or "₹60-80L")
    cgpa_pct = parse_cgpa_to_pct(profile.cgpa or "65")
    backlogs = parse_backlogs(profile.backlogs or "None")
    gap_yrs = parse_gap_years(profile.gap_years or "None")
    ielts_score = parse_ielts_score(profile.test_score or "0")
    intake_month = parse_intake_month(profile.intake or "Sep 2026")
    course = profile.course_pref or "Other Masters"
    post_study = profile.post_study or "Open to Either"
    career_goal = profile.career_goal or "Not yet decided"
    study_motivation = profile.study_motivation or []
    country_pref = profile.country_pref or ["No Preference"]
    test_status = profile.test_status or "Not Started Yet"
    univ_pref = profile.univ_pref or "No preference"

    scores = {}
    for country in eligible_countries:
        data = COUNTRY_DB[country]
        s = data["scoring"]
        total = 0.0

        # === A. Financial Alignment (30 pts) ===
        # A1. Budget Fit (15 pts)
        avg_cost = s["total_1yr_cost_avg_inr"]
        over_pct = (avg_cost - budget_upper) / budget_upper if avg_cost > budget_upper else 0
        if over_pct <= 0:
            total += 15
        elif over_pct <= 0.10:
            total += 12
        elif over_pct <= 0.20:
            total += 9
        elif over_pct <= 0.30:
            total += 5
        elif over_pct <= 0.40:
            total += 2
        else:
            total += 0

        # A2. ROI — highest weight, primary differentiator (15 pts)
        salary = s["avg_salary_inr"]
        if s.get("uae_tax_free"):
            salary = salary * 1.3
        roi = salary / avg_cost if avg_cost > 0 else 0
        if roi >= 2.5:
            total += 15
        elif roi >= 2.0:
            total += 12
        elif roi >= 1.5:
            total += 9
        elif roi >= 1.0:
            total += 5
        else:
            total += 2

        # === B. Post-Study Goal (25 pts) ===
        # B1. Settlement (15 pts)
        if post_study == "Stay Abroad Permanently":
            total += s["pr_score_stay_abroad"]
        elif post_study == "Return to India":
            total += s["pr_score_return_india"]
        else:  # Open to Either
            total += (s["pr_score_stay_abroad"] + s["pr_score_return_india"]) / 2

        # B2. Career Goal × Ecosystem (10 pts)
        mapped_goal = CAREER_GOAL_MAP.get(career_goal, career_goal)
        cg_score = s["career_goal_scores"].get(mapped_goal, s["career_goal_scores"].get(career_goal, 6))
        total += cg_score

        # === C. Course-Country Strength (20 pts) ===
        cs_score = s["course_strength"].get(course, 8)
        # Adjust for univ_pref
        if univ_pref == "Top 50 QS only":
            top50_countries = ["USA", "UK", "Singapore", "Canada", "Australia"]
            if country not in top50_countries:
                cs_score = max(2, cs_score * 0.4)
        total += cs_score

        # === D. Intake & Timeline (8 pts) ===
        available_months = s["intakes_months"]
        min_diff = min(abs(intake_month - m) for m in available_months)
        min_diff = min(min_diff, 12 - min_diff)  # handle wraparound
        if min_diff == 0:
            total += 8
        elif min_diff <= 3:
            total += 5
        elif min_diff <= 6:
            total += 2
        else:
            total += 0

        # === E. Academic Profile (8 pts) ===
        # E1. CGPA (4 pts)
        cgpa_diff = cgpa_pct - s["cgpa_min_pct"]
        if cgpa_diff >= 10:
            total += 4
        elif cgpa_diff >= 0:
            total += 3
        elif cgpa_diff >= -5:
            total += 2
        elif cgpa_diff >= -10:
            total += 1
        else:
            total += 0

        # E2. Backlogs (2 pts)
        if backlogs == 0:
            total += 2
        elif backlogs <= 2 and backlogs <= s["backlogs_allowed"]:
            total += 1
        elif backlogs <= 5 and backlogs <= s["backlogs_allowed"]:
            total += 0.5
        else:
            total += 0

        # E3. Gap years (2 pts)
        if gap_yrs <= s["gap_years_allowed"] - 1:
            total += 2
        elif gap_yrs <= s["gap_years_allowed"]:
            total += 1
        elif gap_yrs <= s["gap_years_allowed"] + 1:
            total += 0.5
        else:
            total += 0

        # === F. English Test (5 pts) ===
        if test_status == "Have Score" and ielts_score > 0:
            diff = ielts_score - s["ielts_min"]
            if diff >= 0.5:
                total += 5
            elif diff >= 0:
                total += 4
            elif diff >= -0.5:
                total += 2
        elif test_status in ["Booked \u2013 Not Appeared", "Preparing"]:
            total += 2
        else:  # Not Started Yet
            total += 1

        # === G. Motivation Tags (4 pts) ===
        motivation_score = 0.0
        for mot in study_motivation:
            for tag in s["motivation_tags"]:
                if mot.lower() in tag.lower() or tag.lower() in mot.lower():
                    motivation_score += 0.75
                    break
        total += min(4.0, motivation_score)

        # === H. Country Preference Bonus (+5) ===
        if country_pref and "No Preference" not in country_pref:
            if country in country_pref:
                total += 5

        scores[country] = round(total, 2)

    # === BONUS: Best ROI among eligible set ===
    # Ensures high-ROI countries aren't edged out by marginal course-strength differences.
    # Kept small so course/career-specific strengths still dominate (e.g. UK for LLM).
    if eligible_countries:
        def effective_roi(c):
            sd = COUNTRY_DB[c]["scoring"]
            cost = sd["total_1yr_cost_avg_inr"]
            sal = sd["avg_salary_inr"]
            if sd.get("uae_tax_free"):
                sal = sal * 1.3
            return sal / cost if cost > 0 else 0

        sorted_roi = sorted(eligible_countries, key=effective_roi, reverse=True)
        scores[sorted_roi[0]] = round(scores.get(sorted_roi[0], 0) + 4, 2)   # Best ROI: +4
        if len(sorted_roi) > 1:
            scores[sorted_roi[1]] = round(scores.get(sorted_roi[1], 0) + 2, 2)  # 2nd ROI: +2

        # Best budget fit (lowest average total cost): small nudge
        sorted_cost = sorted(eligible_countries, key=lambda c: COUNTRY_DB[c]["scoring"]["total_1yr_cost_avg_inr"])
        scores[sorted_cost[0]] = round(scores.get(sorted_cost[0], 0) + 2, 2)   # Best budget: +2

    return scores


def get_top3(profile: StudentProfile) -> Tuple[List[str], Dict[str, float], Dict[str, str], Dict]:
    """
    Run full scoring and return top countries with preference context.

    Returns:
        top3              — final list of up to 3 countries for the plan
        scores            — scoring dict for all evaluated countries
        eliminated_reasons— {country: reason} for ALL countries that failed phase 1
        pref_context      — dict with keys:
            forced          list of student-preferred countries that made it in
            ai_picks        list of AI-recommended countries that filled remaining slots
            ineligible_pref {country: reason} for preferred countries that couldn't be included
            ai_bonus        optional single AI recommendation when student picked all 3
    """
    backlogs = parse_backlogs(profile.backlogs or "None")
    eligible = phase1_eliminate(profile)

    # ── Build elimination reasons for ALL ineligible countries ──────────────────
    cgpa_pct = parse_cgpa_to_pct(profile.cgpa or "65")
    eliminated_reasons: Dict[str, str] = {}
    for country, data in COUNTRY_DB.items():
        if country not in eligible:
            s = data["scoring"]
            if backlogs > s["backlogs_allowed"]:
                eliminated_reasons[country] = (
                    f"{backlogs} backlogs — {country} accepts max {s['backlogs_allowed']}"
                )
            elif cgpa_pct < s["cgpa_min_pct"]:
                eliminated_reasons[country] = (
                    f"{cgpa_pct:.0f}% academics — {country} requires minimum {s['cgpa_min_pct']}%"
                )

    # ── Expand eligible pool if needed (no last-resort backlog violations) ──────
    if len(eligible) < 3:
        eliminated = [c for c in ALL_COUNTRIES if c not in eligible]
        backlog_safe = [c for c in eliminated
                        if backlogs <= COUNTRY_DB[c]["scoring"]["backlogs_allowed"]]
        eligible = eligible + backlog_safe[:3 - len(eligible)]

    # ── Handle country preferences ───────────────────────────────────────────────
    raw_pref = profile.country_pref or []
    preferred_valid = [
        c for c in raw_pref
        if c in ALL_COUNTRIES and c != "No Preference"
    ][:3]  # cap at 3

    # Split preferred into eligible (can force-in) and ineligible (explain why)
    forced = [c for c in preferred_valid if c in eligible]
    ineligible_pref: Dict[str, str] = {}
    for c in preferred_valid:
        if c not in eligible:
            reason = eliminated_reasons.get(c, f"{c} does not meet eligibility requirements for your profile")
            ineligible_pref[c] = reason

    # ── Score all eligible countries ─────────────────────────────────────────────
    scores = phase2_score(profile, eligible)

    # ── Determine AI picks to fill remaining slots ───────────────────────────────
    ai_bonus = None
    n_preferred = len(preferred_valid)

    if n_preferred == 0:
        # Pure AI mode — pick top 3
        ranked = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        top3 = [c for c, _ in ranked[:3]]
        ai_picks = top3[:]

    elif n_preferred >= 3 and len(forced) >= 3:
        # All 3 are eligible — show them; find 1 AI bonus outside these 3
        top3 = forced[:3]
        ai_candidates = [c for c in eligible if c not in top3]
        if ai_candidates:
            ai_bonus = max(ai_candidates, key=lambda c: scores.get(c, 0))
        ai_picks = []

    else:
        # Mixed: force eligible preferred first, fill rest with AI picks
        remaining = [c for c in eligible if c not in forced]
        ai_ranked = sorted(remaining, key=lambda c: scores.get(c, 0), reverse=True)
        n_ai_slots = 3 - len(forced)
        ai_picks = ai_ranked[:n_ai_slots]
        top3 = forced + ai_picks

    pref_context = {
        "forced": forced,
        "ai_picks": [c for c in top3 if c not in forced],
        "ineligible_pref": ineligible_pref,
        "ai_bonus": ai_bonus,
        "n_preferred": n_preferred,
    }

    return top3, scores, eliminated_reasons, pref_context
