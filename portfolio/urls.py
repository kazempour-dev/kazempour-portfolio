from django.urls import path
from . import views

urlpatterns = [
    path('media/profile/portrait/', views.profile_portrait, name='profile_portrait'),
    path('media/assets/<int:pk>/', views.media_asset, name='media_asset'),
    path('media/assets/<int:pk>/poster/', views.media_poster, name='media_poster'),
    path('media/projects/<uuid:public_id>/', views.project_image, name='project_image'),
    path('', views.home, name='home'),
    path('about/', views.about, name='about'),
    path('projects/', views.project_list, name='project_list'),
    path('projects/<uuid:public_id>/', views.project_detail, name='project_detail'),
    path('projects/<uuid:public_id>/preview/', views.project_preview, name='project_preview'),
    path('contact/', views.contact, name='contact'),
]
