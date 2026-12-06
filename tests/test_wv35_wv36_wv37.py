from modules.scoring import calculate_final_score
from modules.recommendation import generate_recommendation


def test_wv35_scoring_parity_with_valuation_bonus():
    """W-V35: calculate_final_score includes valuation_bonus and data_completeness."""
    score_no_bonus = calculate_final_score(
        value_score=80,
        technical_score=75,
        risk_score=70,
        market_score=60,
        growth_score=10,
        sentiment_score=50.0,
        max_score_used=100,
        data_completeness=1.0,
        valuation_bonus=0.0,
    )
    score_with_bonus = calculate_final_score(
        value_score=80,
        technical_score=75,
        risk_score=70,
        market_score=60,
        growth_score=10,
        sentiment_score=50.0,
        max_score_used=100,
        data_completeness=1.0,
        valuation_bonus=10.0,
    )
    assert score_with_bonus.final_score == min(score_no_bonus.final_score + 10.0, 100)


def test_wv36_data_completeness_hard_gate_minimal():
    """W-V36: <50% data completeness must return RESEARCH_ONLY."""
    rec = generate_recommendation(
        final_score=90,
        technical_score=85,
        rr_ratio=2.5,
        trend="BULLISH",
        market_regime="BULL MARKET",
        data_completeness=0.25,
    )
    assert rec == "RESEARCH_ONLY"


def test_wv36_data_completeness_partial_cap():
    """W-V36: 50-75% data completeness must cap STRONG BUY / BUY to HOLD."""
    rec = generate_recommendation(
        final_score=90,
        technical_score=85,
        rr_ratio=2.5,
        trend="BULLISH",
        market_regime="BULL MARKET",
        data_completeness=0.60,
    )
    assert rec == "HOLD"


def test_wv36_data_completeness_substantial_allows_strong_buy():
    """W-V36: >=75% data completeness allows STRONG BUY."""
    rec = generate_recommendation(
        final_score=90,
        technical_score=85,
        rr_ratio=2.5,
        trend="BULLISH",
        market_regime="BULL MARKET",
        data_completeness=0.80,
    )
    assert rec == "STRONG BUY"


def test_wv37_negative_eps_forces_avoid():
    """W-V37: Negative EPS must override all recommendations to AVOID."""
    rec = generate_recommendation(
        final_score=90,
        technical_score=85,
        rr_ratio=3.0,
        trend="BULLISH",
        market_regime="BULL MARKET",
        data_completeness=1.0,
        eps=-2000,
    )
    assert rec == "AVOID"
