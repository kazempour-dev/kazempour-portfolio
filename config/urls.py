"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.conf.urls.i18n import i18n_patterns
from django.urls import include, path
from django.utils.translation import gettext_lazy as _
from portfolio import views
from portfolio import seo

admin.site.site_header = _("Portfolio administration")
admin.site.site_title = _("Portfolio")
admin.site.index_title = _("Site content")

urlpatterns = [
    path('robots.txt', seo.robots_txt, name='robots_txt'),
    path('sitemap.xml', seo.sitemap_xml, name='sitemap'),
    path('site.webmanifest', seo.web_manifest, name='web_manifest'),
    path('favicon.ico', seo.icon('favicon.ico')),
    path('apple-touch-icon.png', seo.icon('img/apple-touch-icon.png')),
    path('apple-touch-icon-precomposed.png', seo.icon('img/apple-touch-icon.png')),
    path('admin/language/', include('portfolio.admin_urls')),
    path('admin/site-guide/', views.admin_site_guide, name='admin_site_guide'),
    path('admin/', admin.site.urls),
    path('i18n/', include('django.conf.urls.i18n')),
]
urlpatterns += i18n_patterns(path('', include('portfolio.urls')), prefix_default_language=False)
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
