from django.urls import path

from . import views

urlpatterns = [
    path('explore/', views.explore, name='explore'),
    path('settings/', views.settings_page, name='settings'),
    path('settings/delete/', views.delete_account, name='delete_account'),
    path('backup/download/', views.download_full_backup, name='download_backup'),
    # admin panel: its own address and login, superusers only
    path('admin-panel/login/', views.admin_login, name='admin_login'),
    path('admin-panel/', views.admin_dashboard, name='admin_dashboard'),
    path('admin-panel/transactions/', views.admin_transactions, name='admin_transactions'),
    path('admin-panel/transactions/<int:pk>/status/', views.admin_transaction_status, name='admin_transaction_status'),
    path('admin-panel/users/', views.admin_users, name='admin_users'),
    path('admin-panel/users/<int:pk>/', views.admin_user, name='admin_user'),
    path('admin-panel/users/<int:pk>/toggle/', views.admin_user_toggle, name='admin_user_toggle'),
    path('admin-panel/users/<int:pk>/delete/', views.admin_user_delete, name='admin_user_delete'),
]
