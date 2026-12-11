from django.urls import path

from . import data_admin, views

admin_only = views.superuser_required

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
    path('admin-panel/data/', admin_only(data_admin.data_index), name='data_index'),
    path('admin-panel/data/<str:app>/<str:model>/', admin_only(data_admin.data_list), name='data_list'),
    path('admin-panel/data/<str:app>/<str:model>/add/', admin_only(data_admin.data_edit), name='data_add'),
    path('admin-panel/data/<str:app>/<str:model>/<int:pk>/', admin_only(data_admin.data_edit), name='data_edit'),
    path('admin-panel/data/<str:app>/<str:model>/<int:pk>/delete/', admin_only(data_admin.data_delete), name='data_delete'),
    path('admin-panel/data/users/<int:pk>/password/', admin_only(data_admin.data_password), name='data_password'),
    path('admin-panel/users/', views.admin_users, name='admin_users'),
    path('admin-panel/users/<int:pk>/', views.admin_user, name='admin_user'),
    path('admin-panel/users/<int:pk>/toggle/', views.admin_user_toggle, name='admin_user_toggle'),
    path('admin-panel/users/<int:pk>/delete/', views.admin_user_delete, name='admin_user_delete'),
]
