from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.auth.decorators import login_required
from django.urls import include, path, re_path
from django.views.static import serve
from rest_framework import routers
from rest_framework.authtoken.views import obtain_auth_token

from blog import views as blog_views
from guard import views as guard_views


@login_required
def media(request, path):
    # 02 블로그(Post) 사진. 02까지는 로그인 없이 열렸는데 F3 이후 로그인한 사람만 볼 수 있게 함
    # (DeskGuard 감지 사진은 여기가 아니라 비공개 저장소에서 권한 확인 후 내려줌)
    return serve(request, path, document_root=settings.MEDIA_ROOT)


# REST API (/api_root/) : 02 포토블로그 API + DeskGuard API
router = routers.DefaultRouter()
router.register('Post', blog_views.IntruderImage)                       # 강의 코드 ch08 게시 API (02)
router.register('archive', blog_views.ArchiveSummary, basename='archive')  # 02 편의 기능
router.register('devices', guard_views.DeviceViewSet, basename='device')   # 책상 카메라 설정·현황
router.register('events', guard_views.EventViewSet, basename='event')      # 감지 이벤트 (사진)

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include('django.contrib.auth.urls')),   # 웹 로그인/로그아웃
    path('api_root/', include(router.urls)),
    path('api-token-auth/', obtain_auth_token),               # 아이디·비밀번호 -> 토큰
    # Browsable API(/api_root/) 오른쪽 위 로그인 링크
    path('api-auth/', include('rest_framework.urls')),
    path('blog/', include('blog.urls')),                      # 02 포토블로그 화면
    path('', include('guard.urls')),                          # DeskGuard 화면
    re_path(r'^media/(?P<path>.*)$', media),
]

urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
