# SPDX-License-Identifier: MIT
import os, io, contextlib, struct, sys, tempfile
from pathlib import Path
from unittest.mock import patch, call
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
import daemon as m
import lenovo as b
import model

def stream(points, seconds):
    return [next(v for t, v in reversed(points) if i/2>=t) for i in range(2*seconds)]

class TestService(unittest.TestCase):
    def setUp(self):
        m.STOPPING=False

    def run_loop(self,samples):
        m.STOPPING=False
        result=[]
        live=set()
        stamp=0
        messages=[]
        actions=[]
        seq=iter(samples)
        def rd(fd, n, offset):
            self.assertEqual((fd,n,offset),(50,1,196))
            try:
                x=next(seq)
            except StopIteration:
                m.STOPPING=True
                return b'\x01'
            if isinstance(x,Exception):
                raise x
            if x is None:
                return b''
            return bytes([x])
        def wr(fd, raw):
            self.assertEqual(fd,51)
            a,b,ty,code,val=struct.unpack('@llHHi',raw)
            self.assertEqual((a,b),(0,0))
            if ty==5:
                self.assertEqual(code,1)
                self.assertIn(val,[0,1])
                result.append(val)
            else:
                self.assertEqual((ty,code,val),(0,0,0))
            return len(raw)
        def op(path, flags):
            if path==b.NODE:
                self.assertEqual(flags & os.O_ACCMODE,os.O_RDONLY)
                live.add(50)
                return 50
            self.assertEqual(path,'/dev/uinput')
            self.assertEqual(flags&os.O_ACCMODE,os.O_WRONLY)
            live.add(51)
            return 51
        def ioctl(fd,code,*args):
            self.assertEqual(fd,51)
            actions.append(code)
            if code==0x405c5503:
                self.assertEqual(len(args[0]),92)
        def sleep(s):
            nonlocal stamp
            stamp+=s
        err=None
        with patch.object(b,'device_guard'),patch.object(m,'verify_firmware'),patch.object(Path,'is_file',return_value=True),patch.object(b,'load_module'),patch.object(m,'read_text',return_value='N'),patch.object(b,'read_text',return_value='N'),patch.object(m,'notify',messages.append),patch.object(m,'drop_privileges') as drop,patch.object(m.signal,'signal'),patch.object(m.os,'open',op),patch.object(m.os,'pread',rd),patch.object(m.os,'write',wr),patch.object(m.os,'close',live.remove),patch.object(m.time,'sleep',sleep),patch.object(m.time,'monotonic',lambda:stamp),patch.object(m.fcntl,'ioctl',ioctl),patch.object(Path,'exists',return_value=True),contextlib.redirect_stdout(io.StringIO()):
            try:
                m.run()
            except OSError as exc:
                err=exc
            drop.assert_called_once()
        self.assertEqual(live,set())
        self.assertEqual(actions,[0x40045564,0x4004556d,0x405c5503,0x5501,0x5502])
        self.assertEqual(result[-1],0)
        return result,messages,err

    def test_sequence_1(self):
        result,messages,err=self.run_loop(stream([(0,1),(7,3),(7.5,4),(9.5,2),(25,3),(28.5,1)],35))
        self.assertEqual(result,[0,1,0,0])
        self.assertIsNone(err)
        self.assertEqual(messages.count('READY=1'),1)
        self.assertGreaterEqual(messages.count('WATCHDOG=1'),7)
    def test_sequence_2(self):
        result,messages,err=self.run_loop(stream([(0,1),(8,3),(10,2),(46.6,3),(50.1,1)],60))
        self.assertEqual(result,[0,1,0,0])
        self.assertIsNone(err)
    def test_start_registered_states(self):
        for state in [1,2,3,4]:
            result,messages,err=self.run_loop([state]*12)
            self.assertEqual(result,[int(state!=1),0])
            self.assertIsNone(err)
    def test_suspend_return_to_laptop(self):
        self.assertEqual(self.run_loop([2,2,1,1,1])[0],[1,0,0])
    def test_bounce(self):
        self.assertEqual(self.run_loop([1,1,2,1,1,4,1,1])[0],[0,0])
    def test_read_errors_and_unknown_modes(self):
        for problem in (0,5,255,OSError('mock'),None):
            result,messages,err=self.run_loop([1,1,2,2,problem])
            self.assertIsInstance(err,OSError)
            self.assertEqual(result,[0,1,0])
    def test_write_guard(self):
        with patch.object(b,'read_text',return_value='Y'),patch.object(b,'load_module'),patch.object(m.os,'open') as op:
            with self.assertRaises(m.ConfigurationError): b.readonly_ec()
            op.assert_not_called()
    def test_wrong_model(self):
        with patch.object(model,'read_text',side_effect=['LENOVO','OTHER']),patch.object(b,'load_module') as mod:
            with self.assertRaises(m.ConfigurationError): b.device_guard()
            mod.assert_not_called()

    def test_reject_on_missing_marker(self):
        with patch.object(b,'device_guard'),patch.object(m.signal,'signal'),patch.object(Path,'is_file',return_value=False),patch.object(b,'readonly_ec') as ec:
            with self.assertRaises(m.ConfigurationError): m.run()
            ec.assert_not_called()

    def test_reject_changed_tables_before_ec(self):
        with tempfile.TemporaryDirectory() as d,patch.object(m,'TABLES',Path(d)),patch.object(m.signal,'signal'),patch.object(b,'device_guard'),patch.object(b,'readonly_ec') as ec:
            with self.assertRaises(m.ConfigurationError): m.fingerprint(Path(d))
            (Path(d)/'DSDT').write_bytes(b'DSDT'+bytes(50))
            stamp=m.fingerprint(Path(d))
            m.verify_firmware(stamp)
            (Path(d)/'SSDT1').write_bytes(b'SSDT'+bytes(45))
            with patch.object(Path,'is_file',return_value=True),patch.object(m,'read_text',return_value=stamp):
                with self.assertRaises(m.ConfigurationError): m.run()
            ec.assert_not_called()

    def test_probe_accepted_and_rejected(self):
        with contextlib.redirect_stdout(io.StringIO()):
            samples=iter([1,1,1,4,3,2,2,2,3,1,1,1])
            b.verify_probe(lambda:next(samples),lambda t:None)
            for vals in ([1]*70,[2]*70,[1]*10+[4]*60,[1]*3+[0],[1]*3+[2]*67):
                samples=iter(vals)
                with self.assertRaises(m.ConfigurationError):
                    b.verify_probe(lambda:next(samples),lambda t:None)

    def test_unsafe_module_config(self):
        class Fake:
            stdout='insmod ec_sys.ko.zst write_support=1'
        with patch.object(Path,'is_dir',return_value=False),patch.object(m.subprocess,'run',return_value=Fake()) as run:
            with self.assertRaises(m.ConfigurationError): b.load_module('ec_sys')
            self.assertEqual(run.call_count,1)
    def test_drop_privileges(self):
        with patch.object(m.os,'setgroups') as g,patch.object(m.os,'setresuid') as u,patch.object(m.os,'setresgid') as group,patch.object(m.os,'geteuid',return_value=65534),patch.object(m.os,'getegid',return_value=65534):
            m.drop_privileges()
            g.assert_called_once_with([])
            u.assert_called_once_with(65534,65534,65534)
            group.assert_called_once_with(65534,65534,65534)
    def test_notify_format(self):
        for addr, expected in (('/run/systemd/notify','/run/systemd/notify'),('@mock','\0mock')):
            with patch.object(m,'NOTIFY',addr),patch.object(m.socket,'socket') as sock:
                m.notify('READY=1')
                m.notify('WATCHDOG=1')
                sent=sock.return_value.__enter__.return_value.sendto
                self.assertEqual(sent.call_args_list,[call(b'READY=1',expected),call(b'WATCHDOG=1',expected)])
    def test_no_notify_socket(self):
        with patch.object(m,'NOTIFY',''),patch.object(m.socket,'socket') as sock:
            m.notify('READY=1')
            sock.assert_not_called()

    def test_guard_runs_before_read(self):
        with patch.object(m.signal,'signal'),patch.object(Path,'is_file',return_value=True),patch.object(b,'device_guard',side_effect=m.ConfigurationError('native')),patch.object(b,'readonly_ec') as ec:
            with self.assertRaises(m.ConfigurationError): m.run('trial')
            ec.assert_not_called()

    def test_probe_no_virtual_device(self):
        with patch.object(m.signal,'signal'),patch.object(Path,'is_file',return_value=True),patch.object(b,'device_guard'),patch.object(m,'read_text'),patch.object(m,'verify_firmware'),patch.object(b,'readonly_ec',return_value=55),patch.object(m,'drop_privileges'),patch.object(b,'verify_probe') as probe,patch.object(m,'create_switch') as ui,patch.object(m.os,'close') as close:
            m.run('probe')
            probe.assert_called_once()
            ui.assert_not_called()
            close.assert_called_once_with(55)

    def test_sensor_laptop_start(self):
        with patch.object(m.signal,'signal'),patch.object(Path,'is_file',return_value=True),patch.object(b,'device_guard'),patch.object(m,'read_text'),patch.object(m,'verify_firmware'),patch.object(b,'readonly_ec',return_value=55),patch.object(b,'read_mode',return_value=2),patch.object(m,'create_switch') as ui,patch.object(m.os,'close'):
            with self.assertRaises(m.ConfigurationError): m.run('trial')
            ui.assert_not_called()

if __name__ == '__main__':
    unittest.main()
