from rest_framework import permissions


class IsDeviceOwnerOrReadOnly(permissions.BasePermission):
    """조회는 기기 주인과 공유받은 사람(조회용 계정), 바꾸기는 주인만 (F3)

    목록(queryset) 자체가 볼 수 있는 기기·이벤트로 걸러져 있어서
    여기서는 쓰기 요청만 주인인지 확인한다.
    """

    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        device = getattr(obj, 'device', obj)
        return device.can_edit(request.user)
