from django.urls import path
from . import views

urlpatterns = [
    # --- АВТОРИЗАЦИЯ ---
    path('', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    
    # --- ПАНЕЛЬ МАСТЕРА ---
    path('master/', views.master_dashboard, name='master_dashboard'),
    
    # Работа с оборудованием (Склад)
    path('equipment/', views.equipment_list, name='equipment_list'),
    path('equipment/edit/<int:pk>/', views.edit_equipment, name='edit_equipment'),
    
    # Управление персоналом
    path('employees/', views.user_list, name='user_list'), # Имя 'user_list' важно для редиректов
    path('employees/delete/<int:user_id>/', views.delete_user, name='delete_user'),
    path('employees/history/<int:user_id>/', views.work_history, name='work_history'),
    
    # --- ПАНЕЛЬ СЛЕСАРЯ ---
    path('mechanic/', views.mechanic_dashboard, name='mechanic_dashboard'),
    path('task/start/<int:task_id>/', views.start_task, name='start_task'),
    # Здесь мы используем complete_task, так как во views.py функция называется именно так
    path('task/complete/<int:task_id>/', views.complete_task, name='complete_task'),
    
    # --- ОБЩИЕ ФУНКЦИИ ---
    path('notifications/read/', views.mark_all_read, name='mark_all_read'),
    path('export/tasks/', views.export_tasks_excel, name='export_tasks_excel'),
    path('master/statistics/', views.statistics_view, name='master_statistics'),

    path('task/<int:task_id>/take/', views.take_task_to_work, name='take_task_to_work'),
path('task/<int:task_id>/complete/', views.complete_task, name='complete_task'),
]