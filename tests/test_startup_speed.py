import time
import unittest
from unittest.mock import AsyncMock

from ble_worker import BLEWorker


class StartupSpeedTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.worker = BLEWorker()
        self.worker._write_control = AsyncMock()
        self.worker._control_owned = True

    async def test_reapply_after_motion_not_during_countdown(self):
        w = self.worker
        await w._command('start', 2.0)
        w._write_control.reset_mock()
        w._session.speed_kmh = 0.0
        await w._apply_startup_speed()
        w._write_control.assert_not_awaited()
        w._session.speed_kmh = 1.0
        await w._apply_startup_speed()
        w._write_control.assert_awaited_once_with(bytes.fromhex('02 c8 00'))
        await w._apply_startup_speed()
        self.assertEqual(w._write_control.await_count, 1)

    async def test_stop_cancels_pending_speed(self):
        w = self.worker
        await w._command('start', 2.0)
        await w._command('stop', None)
        w._write_control.reset_mock()
        w._session.speed_kmh = 1.0
        await w._apply_startup_speed()
        w._write_control.assert_not_awaited()

    async def test_timeout_does_not_change_later_manual_start(self):
        w = self.worker
        await w._command('start', 2.0)
        w._startup_deadline = time.monotonic() - 1
        w._session.speed_kmh = 1.0
        w._write_control.reset_mock()
        await w._apply_startup_speed()
        w._write_control.assert_not_awaited()
        self.assertIsNone(w._startup_speed)

    async def test_manual_speed_overrides_startup_target(self):
        w = self.worker
        await w._command('start', 2.0)
        w._session.speed_kmh = 1.0
        await w._command('speed', 2.5)
        w._write_control.reset_mock()
        await w._apply_startup_speed()
        w._write_control.assert_not_awaited()
