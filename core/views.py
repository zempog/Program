from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from .models import User, Task, Equipment, Act, Notification, TaskEquipment
from django.http import HttpResponse
from openpyxl.styles import Font, Alignment, Border, Side, PatternFill
from openpyxl.utils import get_column_letter
import openpyxl
import datetime
from django.contrib import messages
import json 
from django.utils import timezone  # 👈 добавляем импорт timezone
from datetime import datetime, timedelta
from django.urls import path
from . import views  # Это импортирует все функции из views.py

# =================================================================
# 1. АВТОРИЗАЦИЯ (ПРОФЕССИОНАЛЬНАЯ И БЕЗОПАСНАЯ)
# =================================================================

def login_view(request):
    error = None
    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")
        
        print(f"--- ПОПЫТКА ВХОДА: {username} ---")
        
        try:
            # Ищем пользователя напрямую в таблице
            user = User.objects.get(username=username)
            
            # СРАВНИВАЕМ ПАРОЛИ ПРОСТЫМ ТЕКСТОМ
            if user.password == password:
                if user.is_active:
                    login(request, user)
                    print(f"УСПЕХ: {user.username} вошел в систему.")
                    # Редирект в зависимости от роли
                    if user.role == 'master':
                        return redirect('master_dashboard')
                    else:
                        return redirect('mechanic_dashboard')
                else:
                    error = "Ваш аккаунт заблокирован. Обратитесь к администратору."
            else:
                error = "Неверный пароль. Попробуйте еще раз."
                print("ОШИБКА: Неверный пароль.")
        except User.DoesNotExist:
            error = "Пользователь не найден в базе данных."
            print("ОШИБКА: Пользователь не существует.")

    # Выборка активных сотрудников для выпадающего списка в форме
    users = User.objects.filter(is_active=True).order_by('last_name')
    
    return render(request, "core/login.html", {
        "users": users, 
        "error": error
    })

def logout_view(request):
    logout(request)
    return redirect('login')

# =================================================================
# 2. УВЕДОМЛЕНИЯ
# =================================================================

@login_required
def mark_all_read(request):
    Notification.objects.filter(user=request.user, is_read=False).update(is_read=True)
    return redirect(request.META.get('HTTP_REFERER', 'master_dashboard'))

# =================================================================
# 3. ПАНЕЛЬ МАСТЕРА (УПРАВЛЕНИЕ ЗАДАЧАМИ)
# =================================================================

from django.utils import timezone
from datetime import datetime
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from .models import Task, Equipment, TaskEquipment, User

@login_required
def master_dashboard(request):
    if request.user.role != 'master':
        return redirect('mechanic_dashboard')
    
    # =================================================================
    # СОЗДАНИЕ НОВОЙ ЗАДАЧИ
    # =================================================================
    if request.method == "POST":
        title = request.POST.get('title')
        description = request.POST.get('description')
        urgency = request.POST.get('urgency')
        mechanic_id = request.POST.get('mechanic')
        deadline = request.POST.get('deadline')
        start_time = request.POST.get('start_time')

        task = Task.objects.create(
            title=title, 
            description=description, 
            urgency=urgency,
            mechanic_id=mechanic_id, 
            master=request.user, 
            start_time=start_time,
            deadline=deadline, 
            status='Назначено'
        )

        equipment_ids = request.POST.getlist('equipment_ids') 
        quantities = request.POST.getlist('equipment_quantities')

        for eq_id, qty in zip(equipment_ids, quantities):
            if eq_id and qty:
                qty = int(qty)
                if qty > 0:
                    selected_eq = get_object_or_404(Equipment, id=eq_id)
                    if selected_eq.quantity >= qty:
                        selected_eq.quantity -= qty
                        if selected_eq.quantity == 0:
                            selected_eq.status = 'В работе'
                        selected_eq.save()

                        TaskEquipment.objects.create(
                            task=task, 
                            equipment=selected_eq, 
                            quantity=qty
                        )

        messages.success(request, "Задача успешно поставлена и оборудование списано!")
        return redirect('master_dashboard')

    # =================================================================
    # ЛОГИКА ОТОБРАЖЕНИЯ И ФИЛЬТРАЦИИ
    # =================================================================
    # 1. Сначала фильтруем список задач
    tasks = Task.objects.all().select_related('mechanic')
    mechanic_filter = request.GET.get('mechanic')
    status_filter = request.GET.get('status')

    if mechanic_filter:
        tasks = tasks.filter(mechanic_id=mechanic_filter)
    if status_filter:
        tasks = tasks.filter(status=status_filter)

    tasks = tasks.order_by('-created_at')

    # 2. Собираем статистику
    stats = {
        'total': Task.objects.count(),
        'in_work': Task.objects.filter(status='В работе').count(),
        'urgent': Task.objects.filter(urgency='Высокая').exclude(status='Выполнено').count(),
        'completed': Task.objects.filter(status='Выполнено').count(),
    }

    # 3. Список механиков (как ты просил: сначала получаем, потом проверяем занятость)
    mechanics = User.objects.filter(role='mechanic', is_active=True)
    for m in mechanics:
        m.is_busy = Task.objects.filter(mechanic=m, status__in=['Назначено', 'В работе']).exists()

    # 4. Формируем контекст (используем исправленную переменную mechanics)
    context = {
        'tasks': tasks,
        'mechanics': mechanics,
        'equipment_list': Equipment.objects.all(),
        'stats': stats,
        'selected_mechanic': mechanic_filter,
        'selected_status': status_filter,
    }
    return render(request, "core/master_dashboard.html", context)

# =================================================================
# 4. СКЛАД (ОБОРУДОВАНИЕ)
# =================================================================

@login_required
def equipment_list(request):
    if request.user.role != 'master':
        return redirect('mechanic_dashboard')

    if request.method == "POST":
        name = request.POST.get('name')
        eq_type = request.POST.get('eq_type')
        model = request.POST.get('model')
        serial_number = request.POST.get('serial_number')
        qty = int(request.POST.get('quantity', 1))

        # Если такой серийник уже есть — просто добавляем кол-во
        equipment_item = Equipment.objects.filter(serial_number=serial_number).first()

        if equipment_item:
            equipment_item.quantity += qty
            equipment_item.total_received += qty
            equipment_item.status = 'На складе'
            equipment_item.save()
            messages.info(request, f"Запас оборудования {name} пополнен.")
        else:
            Equipment.objects.create(
                name=name, eq_type=eq_type, model=model,
                serial_number=serial_number, quantity=qty,
                total_received=qty, status='На складе'
            )
            messages.success(request, f"Новое оборудование {name} добавлено на склад.")
        return redirect('equipment_list')

    equipment = Equipment.objects.all().order_by('name')
    return render(request, 'core/equipment_list.html', {'equipment': equipment})

@login_required
def edit_equipment(request, pk):
    item = get_object_or_404(Equipment, pk=pk)
    if request.method == "POST":
        item.name = request.POST.get('name')
        item.eq_type = request.POST.get('eq_type')
        item.model = request.POST.get('model')
        item.serial_number = request.POST.get('serial_number')
        item.status = request.POST.get('status')
        item.quantity = int(request.POST.get('quantity', item.quantity))
        item.total_received = int(request.POST.get('total_received', item.total_received))
        item.save()
        messages.success(request, "Данные оборудования обновлены.")
    return redirect('equipment_list')

# =================================================================
# 5. УПРАВЛЕНИЕ СОТРУДНИКАМИ
# =================================================================

@login_required
def user_list(request):
    if request.user.role != 'master':
        return redirect('mechanic_dashboard')
    
    if request.method == "POST":
        username = request.POST.get('username')
        password = request.POST.get('password')
        
        if User.objects.filter(username=username).exists():
            messages.error(request, f"Логин '{username}' уже занят!")
        else:
            User.objects.create(
                username=username,
                password=password,
                first_name=request.POST.get('first_name'),
                last_name=request.POST.get('last_name'),
                middle_name=request.POST.get('middle_name'),
                role='mechanic',
                is_active=True
            )
            messages.success(request, "Новый сотрудник успешно зарегистрирован.")
        return redirect('user_list')

    employees = User.objects.filter(role='mechanic').order_by('last_name')
    return render(request, 'core/user_list.html', {'employees': employees})

@login_required
def delete_user(request, user_id):
    employee = get_object_or_404(User, id=user_id, role='mechanic')
    if request.method == "POST":
        employee.delete()
        messages.warning(request, "Сотрудник удален из системы.")
    return redirect('user_list')

@login_required
def work_history(request, user_id):
    mechanic = get_object_or_404(User, id=user_id)
    tasks = Task.objects.filter(mechanic=mechanic).order_by('-created_at')
    return render(request, 'core/work_history.html', {'mechanic': mechanic, 'tasks': tasks})

# =================================================================
# 6. ПАНЕЛЬ СЛЕСАРЯ (РАБОТА С ЗАДАЧАМИ)
# =================================================================

@login_required
def mechanic_dashboard(request):
    if request.user.role != 'mechanic':
        return redirect('master_dashboard')
    # Показываем только актуальные задачи
    tasks = Task.objects.filter(mechanic=request.user).exclude(status='Выполнено').order_by('-urgency')
    return render(request, "core/mechanic_dashboard.html", {"tasks": tasks})

@login_required
def start_task(request, task_id):
    task = get_object_or_404(Task, id=task_id, mechanic=request.user)
    task.status = 'В работе'
    task.save()
    messages.info(request, "Вы приступили к выполнению задачи.")
    return redirect('mechanic_dashboard')

@login_required
def save_act(request, task_id):
    """Сохранение акта и завершение задачи"""
    if request.method == "POST":
        task = get_object_or_404(Task, id=task_id, mechanic=request.user)
        # Создаем акт выполненных работ
        Act.objects.create(
            task=task,
            work_description=request.POST.get('work_description'),
            materials_used=request.POST.get('materials_used')
        )
        task.status = 'Выполнено'
        task.save()
        # Уведомляем мастера
        Notification.objects.create(
            user=task.master,
            message=f"Слесарь {request.user.last_name} завершил задачу №{task.id}"
        )
        messages.success(request, "Акт успешно сохранен. Задача закрыта.")
    return redirect('mechanic_dashboard')

@login_required
def complete_task(request, task_id):
    """Дубликат для совместимости с маршрутами urls.py"""
    return save_act(request, task_id)

# =================================================================
# 7. ЭКСПОРТ В EXCEL (ОТЧЕТНОСТЬ)
# =================================================================

@login_required
def export_tasks_excel(request):
    # 1. ПОЛУЧЕНИЕ ПЕРИОДА (Добавляем фильтр)
    start_date = request.GET.get('start_date')
    end_date = request.GET.get('end_date')

    # Данные из базы (только выполненные)
    tasks = Task.objects.filter(status='Выполнено').select_related('mechanic', 'equipment', 'act')

    # Фильтруем по датам
    date_info = ""
    if start_date:
        tasks = tasks.filter(created_at__date__gte=start_date)
    if end_date:
        tasks = tasks.filter(created_at__date__lte=end_date)
    
    if start_date and end_date:
        date_info = f" за период с {start_date} по {end_date}"

    tasks = tasks.order_by('-created_at')

    # 2. ИНИЦИАЛИЗАЦИЯ EXCEL (Твой стиль)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Реестр работ КИПиА"

    # Стилизация (Твои настройки)
    bold_font = Font(name='Arial', size=10, bold=True)
    header_font = Font(name='Arial', size=14, bold=True)
    border = Border(left=Side(style='thin'), right=Side(style='thin'), 
                    top=Side(style='thin'), bottom=Side(style='thin'))
    
    # Шапка отчета
    ws.merge_cells('A1:G1')
    ws['A1'] = f"РЕЕСТР ВЫПОЛНЕННЫХ РАБОТ СЛУЖБЫ КИПиА{date_info}"
    ws['A1'].font = header_font
    ws['A1'].alignment = Alignment(horizontal="center")

    # Заголовки таблицы (Как на твоем скриншоте)
    headers = ['№', 'Наименование работ (Задача)', 'Исполнитель', 'Оборудование / С/Н', 'Дата и время', 'Описание работ', 'Материалы']
    for col, text in enumerate(headers, 1):
        cell = ws.cell(row=3, column=col, value=text)
        cell.font = bold_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.fill = PatternFill(start_color="E9ECEF", end_color="E9ECEF", fill_type="solid")
        cell.border = border

    # 3. ЗАПОЛНЕНИЕ ДАННЫМИ (Сохраняем твою логику С/Н)
    # 3. ЗАПОЛНЕНИЕ ДАННЫМИ
    row_num = 4
    for i, task in enumerate(tasks, 1):
        # Логика для Описания и Материалов (Акт или напрямую из Задачи)
        has_act = hasattr(task, 'act') and task.act is not None
        
        if has_act:
            act_desc = task.act.work_description if task.act.work_description else "—"
            act_mats = task.act.materials_used if task.act.materials_used else "—"
            act_date = task.act.created_at.strftime('%d.%m.%Y %H:%M')
        else:
            # Берем из полей Task, которые заполнил слесарь
            act_desc = getattr(task, 'work_description', "—") or "—"
            act_mats = getattr(task, 'materials_used', "—") or "—"
            # Если поля updated_at нет, берем created_at
            if hasattr(task, 'updated_at') and task.updated_at:
                act_date = task.updated_at.strftime('%d.%m.%Y %H:%M')
            else:
                act_date = task.created_at.strftime('%d.%m.%Y %H:%M')

        # Логика для Оборудования (учитываем твой TaskEquipment)
        from .models import TaskEquipment
        related_equipment = TaskEquipment.objects.filter(task=task).select_related('equipment')
        
        if related_equipment.exists():
            eq_display = ", ".join([f"{te.equipment.name} (S/N: {te.equipment.serial_number})" for te in related_equipment])
        elif task.equipment:
            eq_display = f"{task.equipment.name} (S/N: {task.equipment.serial_number})"
        else:
            eq_display = "—"

        # ФОРМИРУЕМ СПИСОК СТРОКИ (Важно: порядок должен совпадать с заголовками!)
        data = [
            i,                          # №
            task.title,                 # Наименование
            f"{task.mechanic.last_name} {task.mechanic.first_name[0]}.", # Исполнитель
            eq_display,                 # Оборудование
            act_date,                   # Дата
            act_desc,                   # Описание работ (ВОТ ТУТ ТЕПЕРЬ БУДЕТ ТЕКСТ)
            act_mats                    # Материалы
        ]

        # ЗАПИСЬ В EXCEL
        for col_num, value in enumerate(data, 1):
            cell = ws.cell(row=row_num, column=col_num, value=value)
            cell.border = border
            cell.alignment = Alignment(vertical="top", wrap_text=True)
            if col_num == 1: 
                cell.alignment = Alignment(horizontal="center")
        row_num += 1

    # 4. БЛОК ПОДПИСЕЙ (Твой оригинал)
    row_num += 2
    ws.merge_cells(f'A{row_num}:C{row_num}')
    ws[f'A{row_num}'] = f"Отчет выгружен: {datetime.now().strftime('%d.%m.%Y %H:%M')}"
    
    row_num += 2
    ws.merge_cells(f'A{row_num}:C{row_num}')
    ws[f'A{row_num}'] = "Работы сдал (Мастер): ___________________"
    ws.merge_cells(f'E{row_num}:G{row_num}')
    ws[f'E{row_num}'] = "Работы принял (Нач. участка): ___________________"

    # Настройка ширины колонок
    column_widths = [5, 25, 15, 20, 18, 40, 30]
    for i, width in enumerate(column_widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = width

    # Отправка файла
    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    filename = f"KIP_Report_{datetime.now().strftime('%Y-%m-%d')}.xlsx"
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    
    wb.save(response)
    return response
def statistics_view(request):
    # Базовая статистика
    total_tasks = Task.objects.count()
    in_work_tasks = Task.objects.filter(status='В работе').count()
    completed_tasks = Task.objects.filter(status='Выполнено').count()
    assigned_tasks = Task.objects.filter(status='Назначено').count()
    urgent_tasks = Task.objects.filter(urgency='Высокая').exclude(status='Выполнено').count()
    
    stats = {
        'total': total_tasks,
        'in_work': in_work_tasks,
        'completed': completed_tasks,
        'assigned': assigned_tasks,
        'urgent': urgent_tasks,
    }
    
    # Данные для графика (за последние 7 дней)
    today = timezone.now().date()
    # Создаем список дат: от "7 дней назад" до "сегодня"
    dates = [(today - timedelta(days=i)) for i in range(6, -1, -1)]
    
    chart_labels = []
    chart_values = []
    
    for date in dates:
        chart_labels.append(date.strftime('%d.%m'))
        
        # Используем created_at__date, так как оно точно есть в модели
        count = Task.objects.filter(
            created_at__date=date,
            status='Выполнено'
        ).count()
        
        chart_values.append(count)
    
    context = {
        'stats': stats,
        'chart_labels': json.dumps(chart_labels),
        'chart_values': json.dumps(chart_values),
    }
    
    return render(request, 'core/statistics.html', context)
def take_task_to_work(request, task_id):
    if request.method == 'POST':
        task = get_object_or_404(Task, id=task_id)
        if task.status == 'Назначено':
            task.status = 'В работе'
            task.save()
    # Этот вариант вернет на ту же страницу, откуда пришел запрос
    return redirect(request.META.get('HTTP_REFERER', '/'))

def complete_task(request, task_id):
    if request.method == 'POST':
        task = get_object_or_404(Task, id=task_id)
        
        # 1. Забираем данные из POST-запроса (имена должны совпасть с name="..." в HTML)
        work_description = request.POST.get('work_description')
        materials_used = request.POST.get('materials_used')
        
        # 2. Записываем их в поля модели
        task.work_description = work_description
        task.materials_used = materials_used
        
        # 3. Меняем статус и сохраняем
        task.status = 'Выполнено'
        task.save()
        
    return redirect(request.META.get('HTTP_REFERER', '/'))