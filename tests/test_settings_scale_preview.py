import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication, QAbstractSpinBox, QScrollArea, QWidget

from settings_dialog import NoWheelDoubleSpinBox, SettingsDialog


class SettingsParent(QWidget):
    def __init__(self):
        super().__init__()
        self.settings = {
            "lang": "ru",
            "scale": 100,
            "hk_show": "f1",
            "hk_coords": "f2",
            "use_fee": True,
            "fee_percent": 0.1,
            "fee_taker": 0.05,
            "fee_maker": 0.05,
            "fee_rates": {},
            "calc_exchange": "binance",
            "calc_market": "futures",
            "auto_dep_enabled": False,
            "auto_dep_exchange": "binance",
            "auto_dep_market": "futures",
            "auto_dep_asset": "USDT",
            "auto_dep_api_key": "",
            "auto_dep_api_secret": "",
            "auto_dep_api_passphrase": "",
            "auto_dep_connected": False,
            "auto_dep_connected_exchange": "",
            "auto_dep_connected_market": "",
            "auto_dep_allow_unverified": False,
            "prec_dep": 2,
            "prec_risk": 2,
            "prec_fee": 3,
            "prec_lev": 1,
        }
        self.applied_scales = []

    def save_settings(self):
        pass

    def refresh_labels(self):
        pass

    def apply_styles(self):
        self.applied_scales.append(self.settings["scale"])

    def rebind_hotkeys(self):
        pass

    def update_calc(self):
        pass

    def schedule_update_calc(self):
        pass

    def _apply_auto_deposit_sync(self, force_now=False):
        pass


class SettingsScalePreviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_scale_change_applies_immediately_and_cancel_restores_previous_value(self):
        parent = SettingsParent()
        dialog = SettingsDialog(parent)
        original_size = dialog.size()
        self.assertEqual(dialog.scale_actual[-3:], [130, 140, 150])

        dialog.cb_scale.setCurrentIndex(dialog.scale_actual.index(150))

        self.assertEqual(parent.settings["scale"], 150)
        self.assertEqual(parent.applied_scales, [150])
        self.assertGreater(dialog.width(), original_size.width())
        self.assertIn("font-size: 15pt", dialog.styleSheet())
        self.assertEqual(
            dialog.spin_auto_dep_limit.minimumHeight(),
            dialog.inp_auto_dep_api_key.sizeHint().height(),
        )
        self.assertEqual(
            dialog.spin_auto_dep_limit.font().pointSizeF(),
            dialog.inp_auto_dep_api_key.font().pointSizeF(),
        )

        dialog.reject()

        self.assertEqual(parent.settings["scale"], 100)
        self.assertEqual(parent.applied_scales, [150, 100])
        self.assertEqual(dialog.size(), original_size)

    def test_limit_spinbox_ignores_wheel_until_focused(self):
        class WheelEventStub:
            ignored = False

            def ignore(self):
                self.ignored = True

        spinbox = NoWheelDoubleSpinBox()
        spinbox.setRange(0.01, 1_000_000_000_000.0)
        spinbox.setValue(100)

        spinbox.wheelEvent(WheelEventStub())
        line_edit_event = WheelEventStub()
        spinbox.lineEdit().wheelEvent(line_edit_event)

        self.assertTrue(line_edit_event.ignored)
        self.assertEqual(spinbox.value(), 100)
        self.assertEqual(
            spinbox.buttonSymbols(),
            QAbstractSpinBox.ButtonSymbols.NoButtons,
        )

    def test_limit_editor_requires_click_and_double_click_selects_whole_value(self):
        parent = SettingsParent()
        parent.settings.update(
            {"auto_dep_mode": "capped", "auto_dep_enabled": True}
        )
        dialog = SettingsDialog(parent)
        dialog.spin_auto_dep_limit.setValue(123.45)
        dialog.show()
        self.app.processEvents()
        line_edit = dialog.spin_auto_dep_limit.lineEdit()

        self.assertFalse(line_edit.hasFocus())
        self.assertEqual(line_edit.focusPolicy(), Qt.FocusPolicy.ClickFocus)

        QTest.mouseClick(line_edit, Qt.MouseButton.LeftButton)
        self.app.processEvents()
        self.assertTrue(line_edit.hasFocus())

        QTest.mouseDClick(line_edit, Qt.MouseButton.LeftButton)
        self.assertEqual(line_edit.selectedText(), line_edit.text())
        dialog.reject()

    def test_fee_editor_keeps_independent_rates_per_exchange_and_market(self):
        parent = SettingsParent()
        dialog = SettingsDialog(parent)

        dialog.inp_fee_maker.setText("0.03")
        dialog.inp_fee_taker.setText("0.04")
        dialog.cb_fee_market.setCurrentIndex(
            dialog.cb_fee_market.findData("spot")
        )

        self.assertEqual(dialog.inp_fee_maker.text(), "0.1")
        self.assertEqual(dialog.inp_fee_taker.text(), "0.1")

        dialog.inp_fee_maker.setText("0.08")
        dialog.cb_fee_market.setCurrentIndex(
            dialog.cb_fee_market.findData("futures")
        )

        self.assertEqual(dialog.inp_fee_maker.text(), "0.03")
        self.assertEqual(dialog.inp_fee_taker.text(), "0.04")
        self.assertEqual(
            parent.settings["fee_rates"]["binance"]["spot"],
            {"maker": 0.08, "taker": 0.1},
        )
        self.assertEqual(
            parent.settings["fee_rates"]["binance"]["futures"],
            {"maker": 0.03, "taker": 0.04},
        )

    def test_settings_controls_are_inside_the_scrollable_content(self):
        parent = SettingsParent()
        dialog = SettingsDialog(parent)
        scroll = dialog.findChild(QScrollArea, "SettingsContentScroll")

        self.assertIsNotNone(scroll)
        for widget in (
            dialog.btn_about,
            dialog.btn_donate,
            dialog.cb_scale,
            dialog.combo_lang,
        ):
            self.assertTrue(scroll.widget().isAncestorOf(widget))

        dialog.show()
        self.app.processEvents()
        self.assertGreater(scroll.verticalScrollBar().maximum(), 0)
        dialog.reject()
