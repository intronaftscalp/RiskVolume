import unittest
from unittest.mock import Mock, patch

from cascade_tab import CascadeTab, _paste_cascade_cell_value


class CascadeCellPasteTests(unittest.TestCase):
    def test_min_order_change_is_saved_and_synced_to_main_calculator(self):
        class FakeInput:
            def __init__(self):
                self.value = "6"

            def setText(self, value):
                self.value = value

        main = type(
            "FakeMain",
            (),
            {
                "settings": {},
                "inp_min_order": FakeInput(),
                "save_settings": Mock(),
            },
        )()
        tab = type(
            "FakeTab",
            (),
            {"main": main, "recalc_table": Mock()},
        )()

        CascadeTab.on_min_order_changed(tab, 25.5)

        self.assertEqual(main.settings["scalp_min_order"], 25.5)
        self.assertEqual(main.inp_min_order.value, "25.5")
        main.save_settings.assert_called_once()
        tab.recalc_table.assert_called_once()

    def test_pastes_value_after_editor_and_clipboard_settle(self):
        events = []
        pyautogui = Mock()
        pyautogui.moveTo.side_effect = lambda *args: events.append(("move", *args))
        pyautogui.doubleClick.side_effect = lambda **kwargs: events.append(
            ("double_click", kwargs["interval"])
        )
        keyboard = Mock()
        keyboard.press_and_release.side_effect = lambda key: events.append(("key", key))
        pyperclip = Mock()
        pyperclip.copy.side_effect = lambda value: events.append(("copy", value))
        should_cancel = Mock(return_value=False)

        with patch(
            "cascade_tab.time.sleep",
            side_effect=lambda delay: events.append(("sleep", delay)),
        ):
            completed = _paste_cascade_cell_value(
                pyautogui,
                keyboard,
                pyperclip,
                (120, 240),
                "12.5",
                should_cancel,
            )

        self.assertTrue(completed)
        self.assertEqual(
            [event for event in events if event[0] == "key"],
            [
                ("key", "ctrl+a"),
                ("key", "backspace"),
                ("key", "ctrl+v"),
                ("key", "enter"),
            ],
        )
        self.assertEqual(pyautogui.moveTo.call_args.args, (120, 240))
        pyautogui.doubleClick.assert_called_once_with(interval=0.04)
        self.assertEqual(events.count(("sleep", 0.05)), 2)
        self.assertEqual(
            sum(event[1] for event in events if event[0] == "sleep"),
            0.16,
        )

    def test_cancellation_after_clearing_does_not_paste(self):
        keyboard = Mock()
        should_cancel = Mock(side_effect=[False, False, True])

        with patch("cascade_tab.time.sleep"):
            completed = _paste_cascade_cell_value(
                Mock(),
                keyboard,
                Mock(),
                (120, 240),
                "12.5",
                should_cancel,
            )

        self.assertFalse(completed)
        self.assertEqual(
            [call.args[0] for call in keyboard.press_and_release.call_args_list],
            ["ctrl+a", "backspace"],
        )

    def test_volume_entry_uses_one_fast_fill(self):
        sleeps = []
        pyautogui = Mock()
        keyboard = Mock()
        with patch("cascade_tab.time.sleep", side_effect=sleeps.append):
            completed = _paste_cascade_cell_value(
                pyautogui,
                keyboard,
                Mock(),
                (120, 240),
                "12.5",
                Mock(return_value=False),
                click_settle=0.04,
                paste_settle=0.04,
            )

        self.assertTrue(completed)
        self.assertEqual(sleeps, [0.015, 0.04, 0.01, 0.01, 0.04, 0.025])
        self.assertEqual(pyautogui.doubleClick.call_count, 1)
        self.assertEqual(keyboard.press_and_release.call_count, 4)


if __name__ == "__main__":
    unittest.main()
