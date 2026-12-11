
from django.urls import path
from . import views

app_name = 'notifications'

urlpatterns = [
    path('', views.notification_list, name='list'),
    path('<int:pk>/read/', views.mark_as_read, name='mark_as_read'),
    path('mark-all-read/', views.mark_all_as_read, name='mark_all_read'),
    path('<int:pk>/delete/', views.delete_notification, name='delete'),

    # Push notification routes
    path('vapid-public-key/', views.vapid_public_key, name='vapid_public_key'),
    path('subscribe/', views.subscribe_push, name='subscribe_push'),
    path('unsubscribe/', views.unsubscribe_push, name='unsubscribe_push'),
    path('test-push/', views.test_push_notification, name='test_push'),
]
