import math
from datetime import datetime, timezone
from typing import List, Tuple, Dict, Any, Optional

# Assumes this will be run with the CompetitorApp list
from app.models.schemas import CompetitorApp

class RespectMathEstimator:
    @staticmethod
    def estimate_popularity(competitors: List[CompetitorApp], keyword: str) -> int:
        if not competitors:
            return 5

        n = len(competitors)
        kw_lower = keyword.lower().strip()
        word_count = len(kw_lower.split()) if kw_lower else 1

        # Signal 1: Result count
        result_score = min(25, n * 2.5)

        # Signal 2: Leader strength
        top_half = competitors[: max(n // 2, 1)]
        max_reviews = max((c.review_count or 0) for c in top_half) if top_half else 0
        if max_reviews <= 0:
            leader_score = 0
        elif max_reviews >= 1_000_000:
            leader_score = 30
        else:
            leader_bands = [(10, 1), (100, 5), (1_000, 10), (10_000, 17), (100_000, 24), (1_000_000, 30)]
            leader_score = 0
            for i, (threshold, score) in enumerate(leader_bands):
                if max_reviews < threshold:
                    if i == 0:
                        leader_score = (max_reviews / threshold) * score
                    else:
                        prev_t, prev_s = leader_bands[i - 1]
                        ratio = math.log(max_reviews / prev_t) / math.log(threshold / prev_t)
                        leader_score = prev_s + ratio * (score - prev_s)
                    break
            else:
                leader_score = 30

        # Signal 3: Title match density
        kw_words = set(kw_lower.split()) if kw_lower else set()
        title_matches = 0
        exact_phrase_matches = 0
        for c in competitors:
            title = (c.name or "").lower()
            if kw_lower and kw_lower in title:
                title_matches += 1
                exact_phrase_matches += 1
            elif kw_words and all(w in title for w in kw_words):
                title_matches += 1
        match_ratio = title_matches / n if n > 0 else 0
        title_score = min(20, match_ratio * 40)

        # Signal 4: Market depth (median reviews)
        sorted_counts = sorted((c.review_count or 0) for c in competitors)
        if n % 2 == 1:
            median = sorted_counts[n // 2]
        else:
            median = (sorted_counts[n // 2 - 1] + sorted_counts[n // 2]) / 2

        if median <= 0:
            depth_score = 0
        elif median >= 50_000:
            depth_score = 10
        else:
            depth_bands = [(10, 0.5), (100, 3), (1_000, 5), (10_000, 8), (50_000, 10)]
            depth_score = 0
            for i, (threshold, score) in enumerate(depth_bands):
                if median < threshold:
                    if i == 0:
                        depth_score = (median / threshold) * score
                    else:
                        prev_t, prev_s = depth_bands[i - 1]
                        ratio = math.log(median / prev_t) / math.log(threshold / prev_t)
                        depth_score = prev_s + ratio * (score - prev_s)
                    break
            else:
                depth_score = 10

        # Signal 5: Keyword specificity penalty
        _sp_points = [(1, 0), (2, -3), (3, -8), (4, -15), (5, -22), (6, -28)]
        if word_count <= 1:
            specificity_penalty = 0
        elif word_count >= 6:
            specificity_penalty = -28
        else:
            for i in range(len(_sp_points) - 1):
                lo_w, lo_v = _sp_points[i]
                hi_w, hi_v = _sp_points[i + 1]
                if lo_w <= word_count <= hi_w:
                    t = (word_count - lo_w) / (hi_w - lo_w)
                    specificity_penalty = lo_v + t * (hi_v - lo_v)
                    break
            else:
                specificity_penalty = -28

        # Signal 6: Exact phrase match bonus
        exact_ratio = exact_phrase_matches / n if n > 0 else 0
        exact_bonus = min(15, exact_ratio * 50)

        # Sample dampening
        sample_dampening = min(1.0, n / 10)
        title_score *= sample_dampening
        exact_bonus *= sample_dampening

        # Backfill dampening
        if len(kw_words) > 1:
            relevant_count = 0
            min_overlap = max(1, len(kw_words) * 0.5)
            for c in competitors:
                title_words = set((c.name or "").lower().split())
                if len(kw_words & title_words) >= min_overlap:
                    relevant_count += 1
            relevance_ratio = relevant_count / n if n > 0 else 0
        else:
            relevance_ratio = match_ratio

        relevance = max(0.3, min(1.0, relevance_ratio * 3))
        result_score *= relevance
        leader_score *= relevance
        depth_score *= relevance

        total = int(result_score + leader_score + title_score + depth_score + specificity_penalty + exact_bonus)
        return max(5, min(100, total))

    @staticmethod
    def estimate_downloads(popularity: int) -> Dict[str, Any]:
        """Estimates daily downloads for pos 1-20 based on popularity."""
        if popularity is None:
            popularity = 0
            
        pts = [
            (5, 1), (10, 2), (15, 5), (20, 10), (25, 20), (30, 35), (35, 60),
            (40, 100), (45, 170), (50, 300), (55, 480), (60, 700), (65, 1_000),
            (70, 1_500), (75, 2_500), (80, 4_000), (85, 6_500), (90, 10_000),
            (95, 16_000), (100, 25_000)
        ]
        
        searches = 0
        if popularity <= 0:
            searches = 0
        elif popularity <= pts[0][0]:
            searches = pts[0][1] * (popularity / pts[0][0])
        elif popularity >= pts[-1][0]:
            searches = pts[-1][1]
        else:
            for i in range(1, len(pts)):
                p0, s0 = pts[i - 1]
                p1, s1 = pts[i]
                if popularity <= p1:
                    ratio = (popularity - p0) / (p1 - p0)
                    searches = s0 + ratio * (s1 - s0)
                    break
            else:
                searches = pts[-1][1]

        _TTR = {
            1: 0.30, 2: 0.15, 3: 0.10, 4: 0.07, 5: 0.05, 6: 0.035, 7: 0.025,
            8: 0.018, 9: 0.013, 10: 0.010, 11: 0.007, 12: 0.005, 13: 0.004,
            14: 0.003, 15: 0.0025, 16: 0.002, 17: 0.0015, 18: 0.001, 19: 0.0008, 20: 0.0006
        }
        
        positions = []
        for pos in range(1, 21):
            ttr = _TTR.get(pos, 0.002)
            dl_low = searches * ttr * 0.35
            dl_high = searches * ttr * 0.55
            positions.append({
                "pos": pos,
                "ttr": round(ttr * 100, 2),
                "downloads_low": round(dl_low),
                "downloads_high": round(dl_high)
            })
            
        return {
            "daily_searches": round(searches),
            "positions": positions
        }

    @staticmethod
    def calculate_difficulty(competitors: List[CompetitorApp], keyword: str) -> int:
        if not competitors:
            return 0
            
        n = len(competitors)
        kw_lower = keyword.lower().strip()
        
        rating_counts = [(c.review_count or 0) for c in competitors]
        sorted_counts = sorted(rating_counts)
        if n % 2 == 1:
            median_ratings = sorted_counts[n // 2]
        else:
            median_ratings = (sorted_counts[n // 2 - 1] + sorted_counts[n // 2]) / 2
            
        # 1. Rating Volume (30%)
        if median_ratings <= 0:
            rating_volume = 0
        elif median_ratings >= 100_000:
            rating_volume = 100
        else:
            bands_v = [(50, 5), (200, 15), (500, 30), (2_000, 50), (5_000, 65), (10_000, 78), (25_000, 88), (100_000, 95)]
            rating_volume = 100
            for i, (threshold, score) in enumerate(bands_v):
                if median_ratings < threshold:
                    if i == 0:
                        rating_volume = (median_ratings / threshold) * score
                    else:
                        prev_threshold, prev_score = bands_v[i - 1]
                        ratio = math.log(median_ratings / prev_threshold) / math.log(threshold / prev_threshold)
                        rating_volume = prev_score + ratio * (score - prev_score)
                    break
                    
        # 2. Dominant players (20%)
        log_ceiling = math.log10(10_000_000)
        top_half_size = max(n // 2, 1)
        dominance_total = 0.0
        for i, r in enumerate(rating_counts):
            if r <= 0: continue
            app_dominance = min(1.0, math.log10(max(r, 1)) / log_ceiling)
            weight = 2.0 if i < top_half_size else 1.0
            dominance_total += app_dominance * weight
        weight_sum = 2.0 * top_half_size + 1.0 * max(n - top_half_size, 0)
        dominant_players = min(100, (dominance_total / max(weight_sum, 1)) * 100)

        # 3. Rating Quality (10%)
        weighted_sum = 0.0
        weight_total = 0.0
        for c in competitors:
            rating = c.rating or 0
            reviews = c.review_count or 0
            if rating > 0 and reviews > 0:
                w = math.log1p(reviews)
                weighted_sum += rating * w
                weight_total += w
        avg_quality = (weighted_sum / weight_total) if weight_total > 0 else 0
        
        if avg_quality <= 0:
            rating_quality = 0
        elif avg_quality >= 5.0:
            rating_quality = 100
        else:
            bands_q = [(0.0, 0), (3.0, 20), (3.5, 35), (4.0, 50), (4.3, 70), (4.5, 85), (5.0, 100)]
            rating_quality = 100
            for i in range(1, len(bands_q)):
                threshold, score = bands_q[i]
                if avg_quality < threshold:
                    prev_threshold, prev_score = bands_q[i - 1]
                    ratio = (avg_quality - prev_threshold) / (threshold - prev_threshold)
                    rating_quality = prev_score + ratio * (score - prev_score)
                    break

        # 4. Market Age (10%)
        now = datetime.now(timezone.utc)
        ages = []
        for c in competitors:
            if c.last_updated:
                try:
                    released = datetime.fromisoformat(c.last_updated.replace("Z", "+00:00"))
                    if released.tzinfo is None:
                        released = released.replace(tzinfo=timezone.utc)
                    age_years = (now - released).days / 365.25
                    ages.append(age_years)
                except:
                    pass
        avg_age = sum(ages) / len(ages) if ages else 0
        
        if avg_age <= 0:
            market_age = 0
        elif avg_age >= 10:
            market_age = 100
        else:
            age_bands = [(0.5, 10), (1.0, 20), (2.0, 35), (3.0, 50), (5.0, 70), (8.0, 85), (10.0, 100)]
            market_age = 100
            for i, (threshold, score) in enumerate(age_bands):
                if avg_age < threshold:
                    if i == 0:
                        market_age = (avg_age / threshold) * score
                        break
                    prev_t, prev_s = age_bands[i - 1]
                    ratio = (avg_age - prev_t) / (threshold - prev_t)
                    market_age = prev_s + ratio * (score - prev_s)
                    break
                    
        # 5. Publisher Diversity (10%)
        unique_pubs = len(set(c.developer.lower() for c in competitors if c.developer))
        publisher_diversity = min(100, (unique_pubs / max(n, 1)) * 100)

        # 6. Title Relevance (10%)
        kw_words = set(kw_lower.split()) if kw_lower else set()
        title_match_count = 0
        for c in competitors:
            title = (c.name or "").lower()
            if kw_lower and kw_lower in title:
                title_match_count += 1
            elif kw_words and all(w in title for w in kw_words):
                title_match_count += 1
        title_relevance = min(100, (title_match_count / max(n, 1)) * 100)
        
        # 7. Velocity (10%)
        velocities = []
        for c, age in zip(competitors, ages + [1]*(len(competitors)-len(ages))): # simple padding if ages missed
            if age > 0 and c.review_count:
                velocities.append(c.review_count / max(0.5, age))
        velocities.sort()
        vn = len(velocities)
        if vn > 0:
            if vn % 2 == 1:
                median_vel = velocities[vn // 2]
            else:
                median_vel = (velocities[vn // 2 - 1] + velocities[vn // 2]) / 2
        else:
            median_vel = 0
            
        review_velocity = 0
        if median_vel > 0:
            if median_vel >= 50_000:
                review_velocity = 100
            else:
                v_bands = [(10, 5), (50, 15), (200, 30), (1_000, 50), (5_000, 70), (20_000, 85), (50_000, 95)]
                for i, (threshold, score) in enumerate(v_bands):
                    if median_vel < threshold:
                        if i == 0:
                            review_velocity = (median_vel / threshold) * score
                        else:
                            prev_t, prev_s = v_bands[i - 1]
                            ratio = math.log(median_vel / prev_t) / math.log(threshold / prev_t)
                            review_velocity = prev_s + ratio * (score - prev_s)
                        break

        # Combining
        raw_total = int(
            rating_volume * 0.30 +
            review_velocity * 0.10 +
            dominant_players * 0.20 +
            rating_quality * 0.10 +
            market_age * 0.10 +
            publisher_diversity * 0.10 +
            title_relevance * 0.10
        )
        
        # Apple Specific Dampenings & Backfill overrrides 
        # Optional - we use simplified
        dampening = min(1.0, n / 10)
        raw_total = int(raw_total * dampening)
        
        # Weak leader
        leader_reviews = rating_counts[0] if rating_counts else 0
        if leader_reviews < 1000:
            cap = int(15 + 35 * math.log10(leader_reviews + 1) / math.log10(1001))
            raw_total = min(raw_total, cap)

        return max(1, min(100, raw_total))
