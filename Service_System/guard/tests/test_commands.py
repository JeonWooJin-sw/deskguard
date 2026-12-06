from io import StringIO
from unittest import mock

from django.contrib.auth.models import User
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from guard.models import Device

ENV = {'DESKGUARD_OWNER_PASSWORD': 'owner-pw-test', 'DESKGUARD_VIEWER_PASSWORD': 'viewer-pw-test'}


class AccountsCommandTests(TestCase):

    def run_command(self, *args):
        out = StringIO()
        call_command('deskguard_accounts', *args, stdout=out)
        return out.getvalue()

    @mock.patch.dict('os.environ', ENV)
    def test_creates_owner_device_and_viewer(self):
        out = self.run_command('--owner', 'woojin0399', '--viewer', 'viewer0399', '--device', 'desk-0399')
        device = Device.objects.get(name='desk-0399')
        self.assertEqual(device.owner.username, 'woojin0399')
        self.assertEqual(list(device.viewers.values_list('username', flat=True)), ['viewer0399'])
        self.assertTrue(User.objects.get(username='viewer0399').check_password('viewer-pw-test'))
        self.assertIn('조회용 공유', out)
        self.assertNotIn('pw-test', out)                    # 비밀번호는 출력하지 않음

    @mock.patch.dict('os.environ', ENV)
    def test_running_twice_keeps_existing(self):
        self.run_command('--owner', 'woojin0399', '--device', 'desk-0399')
        out = self.run_command('--owner', 'woojin0399', '--device', 'desk-0399')
        self.assertIn('계정 있음', out)
        self.assertIn('책상 카메라 있음', out)
        self.assertEqual(Device.objects.count(), 1)

    @mock.patch.dict('os.environ', {}, clear=True)
    def test_new_account_needs_password_env(self):
        with mock.patch('sys.stdin.isatty', return_value=False):
            with self.assertRaisesMessage(CommandError, 'DESKGUARD_OWNER_PASSWORD'):
                self.run_command('--owner', 'woojin0399', '--device', 'desk-0399')

    @mock.patch.dict('os.environ', {}, clear=True)
    def test_password_typed_in_terminal(self):
        # PythonAnywhere 콘솔처럼 터미널이면 비밀번호를 화면에 안 보이게 직접 입력
        with mock.patch('sys.stdin.isatty', return_value=True), \
                mock.patch('guard.management.commands.deskguard_accounts.getpass', return_value='typed-pw') as typed:
            self.run_command('--owner', 'woojin0399', '--device', 'desk-0399')
        self.assertIn('woojin0399 비밀번호', typed.call_args.args[0])
        self.assertTrue(User.objects.get(username='woojin0399').check_password('typed-pw'))

    @mock.patch.dict('os.environ', ENV)
    def test_viewer_must_differ_from_owner(self):
        with self.assertRaises(CommandError):
            self.run_command('--owner', 'woojin0399', '--viewer', 'woojin0399', '--device', 'desk-0399')
