import os
import math
import unittest
from unittest.mock import Mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication, QLineEdit

from calculator_tab import DistributionComboBox
from fee_settings import get_fee_rates
from logic import (
    MAX_TRADE_RISK_PERCENT,
    calculate_position_adjustment,
    calculate_risk_data,
    calculate_spot_max_volume,
    clamp_trade_risk_percent,
)
from main import RiskVolumeApp


class SpotRiskSizingTests(unittest.TestCase):
    def test_spot_short_stop_is_capped_at_available_deposit(self):
        cash_risk, volume, leverage, commission = calculate_risk_data(
            deposit=100,
            risk_percent=5,
            stop_percent=0.2,
            fee_percent=0.2,
            max_leverage=1,
        )

        self.assertEqual(volume, 100)
        self.assertEqual(leverage, 1)
        self.assertTrue(math.isclose(cash_risk, 0.4))
        self.assertTrue(math.isclose(commission, 0.2))

    def test_spot_wide_stop_reduces_position_to_requested_risk(self):
        cash_risk, volume, leverage, _ = calculate_risk_data(
            deposit=100,
            risk_percent=5,
            stop_percent=10,
            fee_percent=0.2,
            max_leverage=1,
        )

        self.assertTrue(math.isclose(volume, 100 * 5 / 10.2))
        self.assertTrue(math.isclose(cash_risk, 5))
        self.assertLess(leverage, 1)

    def test_spot_volume_reserves_quote_currency_entry_fee(self):
        max_volume = calculate_spot_max_volume(100, 0.1)
        self.assertTrue(math.isclose(max_volume, 100 / 1.001))

        _, volume, leverage, _ = calculate_risk_data(
            deposit=100,
            risk_percent=5,
            stop_percent=0.2,
            fee_percent=0.2,
            max_volume=max_volume,
        )
        self.assertEqual(volume, max_volume)
        self.assertLessEqual(leverage, 1)

    def test_binance_spot_example_caps_size_below_ten_percent_risk_target(self):
        fees = get_fee_rates({}, "binance", "spot")
        max_volume = calculate_spot_max_volume(
            100, max(fees["maker"], fees["taker"])
        )
        actual_risk, volume, leverage, commission = calculate_risk_data(
            deposit=100,
            risk_percent=10,
            stop_percent=0.1,
            fee_percent=fees["maker"] + fees["taker"],
            max_volume=max_volume,
        )

        self.assertTrue(math.isclose(volume, 99.9001, rel_tol=1e-5))
        self.assertTrue(math.isclose(actual_risk, 0.2997, rel_tol=1e-5))
        self.assertTrue(math.isclose(commission, 0.1998, rel_tol=1e-5))
        self.assertLess(leverage, 1)

    def test_futures_sizing_remains_uncapped(self):
        cash_risk, volume, leverage, _ = calculate_risk_data(
            deposit=100,
            risk_percent=5,
            stop_percent=0.2,
            fee_percent=0.2,
        )

        self.assertEqual(cash_risk, 5)
        self.assertEqual(volume, 1250)
        self.assertEqual(leverage, 12.5)

    def test_position_adjustment_respects_spot_balance_cap(self):
        result = calculate_position_adjustment(
            deposit=100,
            target_risk_percent=5,
            current_volume=0,
            stop_entry_percent=1,
            stop_now_percent=1,
            fee_percent=0.2,
            max_volume=100,
        )

        self.assertEqual(result["target_volume"], 100)
        self.assertEqual(result["action"], "add")
        self.assertTrue(math.isclose(result["target_risk_cash"], 1.2))
        self.assertEqual(result["requested_target_risk_cash"], 5)


class MainTradeRiskLimitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt_app = QApplication.instance() or QApplication([])

    def test_risk_percent_is_capped_at_five_without_rounding_lower_values(self):
        self.assertEqual(clamp_trade_risk_percent(5), 5)
        self.assertEqual(clamp_trade_risk_percent(5.01), 5)
        self.assertEqual(clamp_trade_risk_percent(25), 5)
        self.assertEqual(clamp_trade_risk_percent(4.99), 4.99)
        self.assertEqual(clamp_trade_risk_percent("2,75"), 2.75)
        self.assertEqual(MAX_TRADE_RISK_PERCENT, 5)

    def test_main_risk_input_resets_values_above_cap_immediately(self):
        risk_input = QLineEdit("1")
        app = type("FakeApp", (), {"inp_risk": risk_input})()
        risk_input.textChanged.connect(
            lambda text: RiskVolumeApp._enforce_main_risk_limit(app, text)
        )

        risk_input.setText("5.01")
        self.assertEqual(risk_input.text(), "5")
        risk_input.setText("25")
        self.assertEqual(risk_input.text(), "5")
        risk_input.setText("4.99")
        self.assertEqual(risk_input.text(), "4.99")

    def test_distribution_combo_ignores_mouse_wheel(self):
        class WheelEventStub:
            ignored = False

            def ignore(self):
                self.ignored = True

        combo = DistributionComboBox()
        combo.addItems(["Uniform", "Descending", "Manual"])
        combo.setCurrentIndex(0)
        event = WheelEventStub()

        combo.wheelEvent(event)

        self.assertTrue(event.ignored)
        self.assertEqual(combo.currentIndex(), 0)


class ExchangeFeeScheduleTests(unittest.TestCase):
    def test_default_rates_are_specific_to_exchange_and_market(self):
        rates = get_fee_rates({}, "binance", "futures")
        self.assertEqual(rates, {"maker": 0.02, "taker": 0.05})
        self.assertEqual(
            get_fee_rates({}, "okx", "spot"),
            {"maker": 0.08, "taker": 0.1},
        )

    def test_fee_settings_migrate_existing_custom_rates(self):
        settings = RiskVolumeApp._normalize_fee_settings(
            {
                "fee_rates": {},
                "calc_exchange": "binance",
                "calc_market": "futures",
                "fee_maker": 0.01,
                "fee_taker": 0.04,
                "fee_percent": 0.05,
            }
        )

        self.assertEqual(settings["fee_rates"]["binance"]["futures"], {
            "maker": 0.01,
            "taker": 0.04,
        })
        self.assertEqual(settings["fee_percent"], 0.05)

    def test_legacy_defaults_use_vip_zero_schedule(self):
        settings = RiskVolumeApp._normalize_fee_settings(
            {
                "fee_rates": {},
                "calc_exchange": "binance",
                "calc_market": "futures",
                "fee_maker": 0.05,
                "fee_taker": 0.05,
                "fee_percent": 0.1,
            }
        )

        self.assertEqual(settings["fee_maker"], 0.02)
        self.assertEqual(settings["fee_taker"], 0.05)
        self.assertEqual(settings["fee_percent"], 0.07)

    def test_existing_top_selectors_update_fee_pair_without_auto_deposit(self):
        class FakeApp:
            settings = {
                "auto_dep_enabled": False,
                "fee_rates": {},
            }
            cb_quick_dep_exchange = Mock()
            cb_quick_dep_exchange.currentData.return_value = "okx"
            cb_quick_dep_market = Mock()
            cb_quick_dep_market.currentIndex.return_value = 1
            inp_risk = object()
            update_calc = Mock()
            update_position_adjustment_info = Mock()
            save_settings = Mock()

            def _apply_calculator_fee_selection(self, exchange, market):
                RiskVolumeApp._apply_calculator_fee_selection(
                    self, exchange, market
                )

        app = FakeApp()
        RiskVolumeApp.on_quick_deposit_source_changed(app)

        self.assertEqual(app.settings["calc_exchange"], "okx")
        self.assertEqual(app.settings["calc_market"], "spot")
        self.assertEqual(app.settings["fee_maker"], 0.08)
        self.assertEqual(app.settings["fee_taker"], 0.1)
        app.update_calc.assert_called_once()
        app.save_settings.assert_called_once()

    def test_bybit_auto_deposit_keeps_selected_spot_market(self):
        class FakeApp:
            settings = {"auto_dep_enabled": True}
            cb_quick_dep_exchange = Mock()
            cb_quick_dep_exchange.currentData.return_value = "bybit"
            cb_quick_dep_market = Mock()
            cb_quick_dep_market.currentIndex.return_value = 1
            _apply_calculator_fee_selection = Mock()
            refresh_quick_deposit_controls = Mock()
            _get_auto_dep_credentials = Mock(return_value=("", "", ""))
            save_settings = Mock()
            _set_auto_dep_status = Mock()

        app = FakeApp()
        RiskVolumeApp.on_quick_deposit_source_changed(app)

        self.assertEqual(app.settings["auto_dep_market"], "spot")
        app._apply_calculator_fee_selection.assert_called_once_with("bybit", "spot")
        app.save_settings.assert_called_once()


if __name__ == "__main__":
    unittest.main()
