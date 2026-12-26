# SPDX-License-Identifier: MIT
"""Simulate the complete service exchange. No root, DMI, EC, uinput or systemd required."""
import contextlib
import io
import os
from pathlib import Path
import subprocess as sp
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import cli as c
import model
from model import OLD, MAIN, TEST, ConfigurationError

STAMP = 'a'*64


class Setup(unittest.TestCase):
    def setUp(self):
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        self.enter = stack.enter_context
        base = Path(self.enter(tempfile.TemporaryDirectory()))
        for key in ('HISTORY', 'TRIAL', 'PASSED', 'VERIFIED'):
            self.enter(patch.object(c, key, base/key))
        self.now = 0
        self.fail = ''
        self.old = True
        self.running = {MAIN:False, TEST:False, OLD:True}
        self.boot = {MAIN:False, TEST:False, OLD:True}
        self.timer = False
        self.enter(patch.object(c.time, 'sleep', self.delay))
        self.enter(patch.object(c.time, 'monotonic', lambda:self.now))
        self.enter(patch.object(c, 'check_model'))
        self.enter(patch.object(c, 'command', self.run_command))
        self.enter(patch.object(c, 'prop', self.prop))
        self.enter(patch.object(c.acpi, 'inspect', return_value=STAMP))
        self.signature = self.enter(patch.object(c.acpi, 'fingerprint', return_value=STAMP))
        self.ask = self.enter(patch('builtins.input',return_value='ja'))
        self.enter(contextlib.redirect_stdout(io.StringIO()))

    def delay(self, seconds):
        self.now += seconds
        if self.fail=='interrupt' and self.now>5:
            raise KeyboardInterrupt

    def prop(self, unit, field):
        if unit.endswith('.timer'):
            return 'active' if self.timer else 'inactive'
        if field=='LoadState':
            return 'not-found' if unit==OLD and not self.old else 'loaded'
        if field=='ActiveState':
            if self.fail=='crash' and unit==TEST and self.running[unit] and self.now>6:
                return 'failed'
            return 'active' if self.running[unit] else 'inactive'
        if field=='UnitFileState':
            return 'enabled' if self.boot[unit] else 'disabled'
        if field=='StatusText':
            if unit==TEST and self.fail!='idle' and 4<self.now<18:
                return 'Tablet aktiv (TRMD 2)'
            return c.LAPTOP
        raise AssertionError((unit,field))

    def run_command(self,*args,**kwargs):
        if args[0]=='/usr/bin/systemd-run':
            if self.fail=='timer':
                raise OSError('timer')
            self.timer=True
            return
        if args[-1]=='probe':
            self.assertTrue(c.TRIAL.is_file())
            self.assertFalse(any(self.running.values()))
            if self.fail=='probe':
                raise sp.CalledProcessError(1,args)
            return
        self.assertEqual(args[0],c.CTL)
        op,unit=args[1],args[-1]
        if unit.endswith('.timer'):
            self.assertTrue(self.running[OLD])
            self.timer=False
            return
        if self.fail==op+' '+unit:
            raise OSError('simulated failure')
        if op=='stop' or '--now' in args:
            self.running[unit]=False
        if op=='start':
            if unit==MAIN:
                self.assertEqual(c.VERIFIED.read_text().strip(),STAMP)
            self.running[unit]=True
        if op in ('enable','disable'):
            self.boot[unit]=op=='enable'
        self.assertLessEqual(sum(self.running.values()),1)

    def back(self):
        self.assertTrue(self.running[OLD] and self.boot[OLD])
        self.assertFalse(self.running[TEST] or self.running[MAIN] or self.boot[MAIN] or self.timer)
        self.assertFalse(c.TRIAL.exists())

    def test_trial_and_activation_rollback(self):
        c.test()
        self.back()
        self.assertTrue(c.PASSED.exists())
        c.activate()
        self.assertTrue(self.running[MAIN] and self.boot[MAIN])
        self.assertFalse(self.running[OLD] or self.boot[OLD] or c.PASSED.exists())
        c.rollback()
        self.back()
        self.assertFalse(c.VERIFIED.exists() or c.HISTORY.exists())

    def test_fresh_machine_without_predecessor(self):
        self.old=self.running[OLD]=self.boot[OLD]=False
        c.test()
        c.activate()
        self.assertTrue(self.boot[MAIN])
        c.rollback()
        self.assertFalse(any(self.boot.values()) or any(self.running.values()))

    def test_probe_failure(self):
        self.fail='probe'
        with self.assertRaises(sp.CalledProcessError): c.test()
        self.back()
        self.assertFalse(c.PASSED.exists())

    def test_interrupted(self):
        self.fail='interrupt'
        with self.assertRaises(KeyboardInterrupt): c.test()
        self.back()

    def test_recovery_timer_failure(self):
        self.fail='timer'
        with self.assertRaises(OSError): c.test()
        self.back()

    def test_test_start_failure(self):
        self.fail='start '+TEST
        with self.assertRaises(OSError): c.test()
        self.back()

    def test_trial_crash(self):
        self.fail='crash'
        with self.assertRaises(ConfigurationError): c.test()
        self.back()

    def test_no_flip(self):
        self.fail='idle'
        with self.assertRaises(ConfigurationError): c.test()
        self.back()

    def test_cancel(self):
        self.ask.return_value='nein'
        c.test()
        self.back()
        self.assertFalse(c.PASSED.exists())

    def test_expired_ticket(self):
        with self.assertRaises(ConfigurationError): c.activate()
        self.back()

    def test_firmware_change(self):
        c.test()
        self.signature.return_value = 'b'*64
        with self.assertRaises(ConfigurationError): c.activate()
        self.back()

    def test_failed_activation(self):
        for op in ('start '+MAIN, 'enable '+MAIN, 'disable '+OLD):
            self.fail = ''
            self.now=0
            c.test()
            self.fail=op
            with self.assertRaises(OSError): c.activate()
            self.back()
            self.assertFalse(c.VERIFIED.exists() or c.HISTORY.exists())

    def test_old_stopped_but_enabled(self):
        self.running[OLD]=False
        c.test()
        c.activate()
        c.rollback()
        self.assertTrue(self.boot[OLD])
        self.assertFalse(self.running[OLD])

    def test_rollback_after_firmware_change(self):
        c.test()
        c.activate()
        self.signature.return_value = 'b'*64
        with self.assertRaises(ConfigurationError): c.rollback()
        self.assertFalse(any(self.running.values()) or any(self.boot.values()))

    def test_reset_after_firmware_change(self):
        c.test()
        c.activate()
        self.signature.return_value = 'b'*64
        c.reset()
        self.assertFalse(any(self.running.values()) or any(self.boot.values()))
        self.assertFalse(c.HISTORY.exists() or c.VERIFIED.exists())
        c.idle()

    def test_reset_cancelled(self):
        c.test()
        c.activate()
        self.ask.return_value='nein'
        c.reset()
        self.assertTrue(c.HISTORY.exists() and self.boot[MAIN] and self.running[MAIN])

    def test_filter(self):
        self.assertTrue(model.matches('LENOVO','80N4','x86_64'))
        for info in [('LENOVO','80N4','aarch64'),('LENOVO','80N5','x86_64'),('X','80N4','x86_64')]:
            self.assertFalse(model.matches(*info))


if __name__ == '__main__':
    unittest.main()
