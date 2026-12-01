from unittest.mock import Mock, call
import pytest
from menu_bar import NativeMenuBar


def menu():
    bar = object.__new__(NativeMenuBar)
    bar._item = Mock()
    bar._menu = Mock()
    bar._statusbar = Mock()
    return bar


def test_quit_during_menu_tracking():
    bar = menu()
    item = bar._item
    item.button().performClick_.side_effect = lambda _: bar.remove()
    bar._open_menu()
    assert bar._item is None
    bar._statusbar.removeStatusItem_.assert_called_once_with(item)
    item.setMenu_.assert_called_once_with(bar._menu)
    bar._open_menu()
    bar.remove()
    bar._statusbar.removeStatusItem_.assert_called_once()


def test_normal_menu_close_restores_left_click():
    bar = menu()
    bar._open_menu()
    assert bar._item.setMenu_.call_args_list == [call(bar._menu), call(None)]


def test_menu_exception_still_detaches():
    bar = menu()
    bar._item.button().performClick_.side_effect = RuntimeError('menu failed')
    with pytest.raises(RuntimeError):
        bar._open_menu()
    bar._item.setMenu_.assert_called_with(None)
