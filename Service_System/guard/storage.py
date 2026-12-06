import os

from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.utils.deconstruct import deconstructible


@deconstructible
class PrivateMediaStorage(FileSystemStorage):
    """감지 사진 저장소 (F3 사진 보호)

    공통평가 02까지는 사진이 MEDIA_ROOT(/media/)에 저장돼서 주소만 알면 로그인 없이 열렸다.
    감지 사진은 MEDIA_ROOT 밖(PRIVATE_MEDIA_ROOT)에 저장하고 공개 주소를 만들지 않는다.
    사진은 권한을 확인하는 view(/api_root/events/{id}/image/, /events/{id}/image/)로만 내려준다.
    """

    @property
    def base_location(self):
        return settings.PRIVATE_MEDIA_ROOT

    @property
    def location(self):
        return os.path.abspath(self.base_location)

    def url(self, name):
        # 공개 주소가 없음 (admin 화면 등에서 호출돼도 링크를 만들지 않음)
        return ''


private_storage = PrivateMediaStorage()
