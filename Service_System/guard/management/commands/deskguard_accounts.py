"""주인 계정·조회용 계정·책상 카메라를 한 번에 준비 (로컬, PythonAnywhere 공통)

    DESKGUARD_OWNER_PASSWORD=... DESKGUARD_VIEWER_PASSWORD=... \\
    python manage.py deskguard_accounts --owner woojin0399 --viewer viewer0399 --device desk-0399

비밀번호는 코드나 명령줄에 쓰지 않고 환경변수로 받거나, 없으면 화면에서 직접 입력받는다 (새 계정일 때만).
조회용 계정은 책상 카메라의 viewers 에 들어가서 사진·기록을 볼 수만 있다 (F3).
"""
import os
import sys
from getpass import getpass

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from guard.models import Device


class Command(BaseCommand):
    help = '주인 계정, 조회용 계정, 책상 카메라를 만들고 조회용 계정에 공유합니다.'

    def add_arguments(self, parser):
        parser.add_argument('--owner', required=True)
        parser.add_argument('--viewer')
        parser.add_argument('--device', required=True)

    def user(self, username, env_name):
        User = get_user_model()
        user = User.objects.filter(username=username).first()
        if user:
            self.stdout.write(f'계정 있음 : {username}')
            return user
        password = os.environ.get(env_name)
        if not password and sys.stdin.isatty():
            password = getpass(f'{username} 비밀번호 (화면에 안 보임) : ')
        if not password:
            raise CommandError(f'{username} 계정을 새로 만들려면 비밀번호를 입력하거나 환경변수 {env_name} 에 넣어 주세요.')
        user = User.objects.create_user(username, password=password)
        self.stdout.write(f'계정 만듦 : {username}')
        return user

    def handle(self, *args, **options):
        owner = self.user(options['owner'], 'DESKGUARD_OWNER_PASSWORD')
        device, created = Device.objects.get_or_create(owner=owner, name=options['device'])
        self.stdout.write(f"책상 카메라 {'만듦' if created else '있음'} : {device.name} (주인 {owner.username})")
        if options['viewer']:
            viewer = self.user(options['viewer'], 'DESKGUARD_VIEWER_PASSWORD')
            if viewer == owner:
                raise CommandError('조회용 계정은 주인과 다른 계정이어야 합니다.')
            device.viewers.add(viewer)
            self.stdout.write(f'조회용 공유 : {viewer.username} -> {device.name} (보기만 가능)')
