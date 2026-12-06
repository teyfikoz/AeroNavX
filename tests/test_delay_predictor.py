"""Tests for DelayPredictor module."""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from aeronavx.core.delay_predictor import (
    DelayCause,
    DelayPredictor,
    DelayRisk,
    WeatherRiskFactors,
    _parse_metar_weather,
    _weather_risk_score,
    predict_delay,
)


class TestMetarParser:
    def test_clear_conditions(self):
        metar = "KJFK 051251Z 27010KT 9999 FEW040 20/10 A2992"
        wx = _parse_metar_weather(metar)
        assert not wx.has_thunderstorm
        assert not wx.has_fog
        assert not wx.has_freezing
        assert not wx.has_low_visibility
        assert wx.wind_kt == 10.0

    def test_thunderstorm_detected(self):
        metar = "KJFK 051251Z 27018KT 9999 TS SCT040 22/11 A2990"
        wx = _parse_metar_weather(metar)
        assert wx.has_thunderstorm

    def test_fog_detected(self):
        metar = "EGLL 051100Z 09005KT 0400 FG OVC002 08/07 Q1018"
        wx = _parse_metar_weather(metar)
        assert wx.has_fog

    def test_freezing_rain_detected(self):
        metar = "KDFW 051400Z 02010KT 2000 FZRA OVC015 M02/M04 A2988"
        wx = _parse_metar_weather(metar)
        assert wx.has_freezing

    def test_low_visibility(self):
        metar = "EGLL 051100Z 09005KT 0800 BR OVC002 08/07 Q1018"
        wx = _parse_metar_weather(metar)
        assert wx.has_low_visibility
        assert wx.visibility_m == 800.0

    def test_strong_wind(self):
        metar = "KORD 051300Z 28030KT 9999 FEW050 15/02 A2985"
        wx = _parse_metar_weather(metar)
        assert wx.has_strong_wind
        assert wx.wind_kt == 30.0

    def test_none_metar_returns_defaults(self):
        wx = _parse_metar_weather(None)
        assert isinstance(wx, WeatherRiskFactors)
        assert wx.wind_kt == 0.0
        assert wx.visibility_m == 9999.0

    def test_empty_metar_returns_defaults(self):
        wx = _parse_metar_weather("")
        assert not wx.has_thunderstorm


class TestWeatherRiskScore:
    def test_clear_weather_low_score(self):
        wx = WeatherRiskFactors()
        assert _weather_risk_score(wx) < 0.10

    def test_thunderstorm_high_score(self):
        wx = WeatherRiskFactors(has_thunderstorm=True)
        score = _weather_risk_score(wx)
        assert score >= 0.40

    def test_multiple_conditions_capped_at_1(self):
        wx = WeatherRiskFactors(
            has_thunderstorm=True,
            has_low_visibility=True,
            has_freezing=True,
            has_fog=True,
            has_strong_wind=True,
            wind_kt=50.0,
        )
        assert _weather_risk_score(wx) == 1.0

    def test_fog_raises_score(self):
        wx_clear = WeatherRiskFactors()
        wx_fog = WeatherRiskFactors(has_fog=True)
        assert _weather_risk_score(wx_fog) > _weather_risk_score(wx_clear)


class TestDelayPredictor:
    def setup_method(self):
        self.predictor = DelayPredictor()

    def test_basic_prediction_returns_result(self):
        result = self.predictor.predict("JFK", "LHR")
        assert result.origin_iata == "JFK"
        assert result.destination_iata == "LHR"
        assert 0.0 <= result.risk_score <= 1.0
        assert isinstance(result.risk_level, DelayRisk)
        assert result.expected_delay_minutes >= 0.0
        assert result.distance_km > 0.0

    def test_risk_score_increases_with_bad_weather(self):
        good_wx = "KJFK 051251Z 27005KT 9999 FEW040 20/10 A2992"
        bad_wx = "KJFK 051251Z 27030KT 0400 TS FZRA OVC002 M02/M04 A2970"

        result_good = self.predictor.predict("JFK", "LHR", origin_metar=good_wx)
        result_bad = self.predictor.predict("JFK", "LHR", origin_metar=bad_wx)

        assert result_bad.risk_score > result_good.risk_score

    def test_peak_hour_increases_risk(self):
        early_am = datetime(2026, 12, 25, 3, 0, tzinfo=timezone.utc)
        peak_pm = datetime(2026, 12, 25, 17, 0, tzinfo=timezone.utc)

        result_early = self.predictor.predict("JFK", "LAX", departure=early_am)
        result_peak = self.predictor.predict("JFK", "LAX", departure=peak_pm)

        assert result_peak.risk_score > result_early.risk_score

    def test_causes_sum_approximately_to_risk_score(self):
        result = self.predictor.predict("ORD", "LAX")
        cause_total = sum(result.causes.values())
        assert abs(cause_total - result.risk_score) < 0.01

    def test_primary_cause_is_max_contributor(self):
        result = self.predictor.predict("JFK", "LHR")
        max_cause = max(result.causes, key=lambda k: result.causes[k])
        assert result.primary_cause == DelayCause(max_cause)

    def test_risk_level_bands_correct(self):
        result_jfk_lhr = self.predictor.predict("JFK", "LHR")
        if result_jfk_lhr.risk_score < 0.20:
            assert result_jfk_lhr.risk_level == DelayRisk.LOW
        elif result_jfk_lhr.risk_score < 0.45:
            assert result_jfk_lhr.risk_level == DelayRisk.MODERATE
        elif result_jfk_lhr.risk_score < 0.70:
            assert result_jfk_lhr.risk_level == DelayRisk.HIGH
        else:
            assert result_jfk_lhr.risk_level == DelayRisk.SEVERE

    def test_summary_contains_key_info(self):
        result = self.predictor.predict("JFK", "LHR")
        summary = result.summary()
        assert "JFK" in summary
        assert "LHR" in summary
        assert "Risk" in summary
        assert "delay" in summary

    def test_is_high_risk_flag(self):
        result = self.predictor.predict("JFK", "LHR")
        expected = result.risk_level in (DelayRisk.HIGH, DelayRisk.SEVERE)
        assert result.is_high_risk == expected

    def test_batch_predict_returns_all(self):
        routes = [("JFK", "LHR"), ("LAX", "ORD"), ("CDG", "AMS")]
        results = self.predictor.predict_batch(routes)
        assert len(results) == 3

    def test_rank_routes_descending(self):
        routes = [("JFK", "LHR"), ("LAX", "ORD"), ("CDG", "AMS"), ("SYD", "MEL")]
        ranked = self.predictor.rank_routes(routes)
        for i in range(len(ranked) - 1):
            assert ranked[i].risk_score >= ranked[i + 1].risk_score

    def test_severe_weather_metar_produces_high_risk(self):
        severe = "KJFK 051251Z 27030KT 0200 TS FZRA OVC002 M05/M07 A2960"
        result = self.predictor.predict("JFK", "BOS", origin_metar=severe)
        assert result.risk_score > 0.35

    def test_computed_at_is_set(self):
        result = self.predictor.predict("JFK", "LAX")
        assert result.computed_at != ""
        assert "T" in result.computed_at  # ISO format

    def test_hub_scores_are_nonzero(self):
        result = self.predictor.predict("JFK", "LHR")
        assert result.hub_score_origin > 0.0
        assert result.hub_score_destination > 0.0

    def test_convenience_function(self):
        result = predict_delay("JFK", "CDG")
        assert result.origin_iata == "JFK"
        assert result.destination_iata == "CDG"


class TestDelayPredictorWithSklearnModel:
    def test_sklearn_model_override(self):
        """If a model is provided, its probability replaces built-in scoring."""

        class FakeModel:
            def predict_proba(self, X):
                return [[0.3, 0.7]]

        predictor = DelayPredictor(model=FakeModel())
        result = predictor.predict("JFK", "LHR")
        assert abs(result.risk_score - 0.7) < 0.01
        assert result.risk_level in (DelayRisk.HIGH, DelayRisk.SEVERE)

    def test_broken_model_falls_back_gracefully(self):
        """If model.predict_proba raises, built-in score is used."""

        class BrokenModel:
            def predict_proba(self, X):
                raise RuntimeError("model broken")

        predictor = DelayPredictor(model=BrokenModel())
        result = predictor.predict("JFK", "LHR")
        assert 0.0 <= result.risk_score <= 1.0
