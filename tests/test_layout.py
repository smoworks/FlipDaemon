# SPDX-License-Identifier: MIT
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import acpi as m

fw=r'''
    Scope (\_SB.PCI0.LPCB)
    {
       Device (EC0)
       {
           Name (_HID, EisaId ("PNP0C09"))
           OperationRegion (ERAM, EmbeddedControl, Zero, 0x0100)
           Field (ERAM, ByteAcc, Lock, Preserve)
           {
                 A111,   1,
                      ,  7,
                  Offset (0xC4),
                 TRMD,   8,
                 Offset (0xFF),
                 LAST,8
           }
           Method (_Q2C, 0, NotSerialized)
           {
               P80H = 0x2C
               If (((TRMD == 0x03) || (TRMD == 0x04)))
               {
                   Notify (VGBI, 0xCC)
               }
               Else
               {
                   Notify (VGBI, 0xCD)
               }
               Acquire (MSGF, 0xFFFF)
               Notify (AMW1, 0xB0)
               Release (MSGF)
           }
       }
    }
    Scope (\_SB)
    {
       Device (AMW1)
       {
          Method (WMAB, 3, NotSerialized)
          {
              P80H = 0xAB
              If ((Arg1 == One))
              {
                  Return (^^PCI0.LPCB.EC0.TRMD)
              }
          }
       }
    }
'''

class TestLayout(unittest.TestCase):
    def test_exact(self):
        m.check_layout([fw])
        self.assertEqual(m.locate([fw]),(196,0,8))

    def test_wrong_layout(self):
        for other in (fw+fw,fw.replace('EmbeddedControl','SystemMemory'),
                fw.replace('ByteAcc','DWordAcc'),fw.replace('0xC4','0xC5'),
                fw.replace('TRMD,   8','TRMD, 3'),fw.replace('TRMD,   8','TUNK, 8'),
                fw.replace('TRMD == 0x03','TRMD == 0x07'),fw.replace('0x0100','0x0110'),
                fw.replace('Device (EC0)','Device (EC1)'),fw.replace('Offset (0xC4)','Offset (ADDR)')):
            with self.assertRaises(RuntimeError): m.check_layout([other])

    def test_unknown_host_no_tables(self):
        with patch.object(m,'check_model',side_effect=RuntimeError('mismatch')),patch.object(m,'snapshot') as read:
            with self.assertRaises(RuntimeError): m.inspect()
            read.assert_not_called()

    def test_wrong_wmi_no_tables(self):
        with patch.object(m,'check_model'),patch.object(m,'check_wmi',side_effect=RuntimeError('mismatch')),patch.object(m,'snapshot') as read:
            with self.assertRaises(RuntimeError): m.inspect()
            read.assert_not_called()

    def test_child_privileges(self):
        sample = [b'DSDT'+bytes(50)]
        with patch.object(m,'check_model'),patch.object(m,'check_wmi'),patch.object(Path,'is_file',return_value=True),patch.object(m,'snapshot',return_value=sample),patch.object(m.sp,'run') as command:
            self.assertEqual(m.inspect(),m.digest(sample))
            self.assertEqual(command.call_args.kwargs['user'],65534)
            self.assertEqual(command.call_args.kwargs['group'],65534)
            self.assertEqual(command.call_args.kwargs['extra_groups'],[])

    def test_profile_in_digest(self):
        val = m.digest([b'DSDT'])
        with patch.dict(m.PROFILE,{'model':'other'}):
            self.assertNotEqual(val,m.digest([b'DSDT']))

if __name__ == '__main__':
    unittest.main()
