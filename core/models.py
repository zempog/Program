from django.db import models
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin

# --- МЕНЕДЖЕР ПОЛЬЗОВАТЕЛЕЙ ---
class MyUserManager(BaseUserManager):
    def create_user(self, username, password=None, **extra_fields):
        if not username:
            raise ValueError('Логин (username) должен быть указан')
        
        extra_fields.setdefault('is_active', True)
        user = self.model(username=username, **extra_fields)
        
        # СОХРАНЯЕМ ПАРОЛЬ ТЕКСТОМ (БЕЗ ХЕШИРОВАНИЯ)
        user.password = password  
        user.save(using=self._db)
        return user

    def create_superuser(self, username, password=None, **extra_fields):
        extra_fields.setdefault('role', 'master')
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        return self.create_user(username, password, **extra_fields)

# --- ПОЛЬЗОВАТЕЛИ ---
class User(AbstractBaseUser, PermissionsMixin):
    ROLE_CHOICES = [('master', 'Мастер'), ('mechanic', 'Слесарь')]
    
    username = models.CharField(max_length=50, unique=True)
    password = models.CharField(max_length=255) # Будет храниться 'pas123'
    
    last_name = models.CharField(max_length=50)
    first_name = models.CharField(max_length=50)
    middle_name = models.CharField(max_length=50, blank=True, null=True)
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default='mechanic')
    
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False) 
    last_login = models.DateTimeField(blank=True, null=True)

    objects = MyUserManager()

    USERNAME_FIELD = 'username'
    REQUIRED_FIELDS = ['last_name', 'first_name']

    # ПЕРЕОПРЕДЕЛЯЕМ ПРОВЕРКУ ПАРОЛЯ (ПРОСТОЕ СРАВНЕНИЕ СТРОК)
    def check_password(self, raw_password):
        return raw_password == self.password

    class Meta:
        db_table = 'users'

    def __str__(self):
        return f"{self.last_name} {self.first_name}"

# --- ОБОРУДОВАНИЕ ---
class Equipment(models.Model):
    name = models.CharField(max_length=255)
    eq_type = models.CharField(max_length=100)
    model = models.CharField(max_length=100)
    serial_number = models.CharField(max_length=100, unique=True)
    status = models.CharField(max_length=50, default='На складе')
    quantity = models.IntegerField(default=1)
    total_received = models.IntegerField(default=1)
    
    class Meta:
        db_table = 'equipment'

# --- ЗАДАЧИ ---
class Task(models.Model):
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, null=True)
    urgency = models.CharField(max_length=20)
    status = models.CharField(max_length=20, default='Назначено')
    
    equipment = models.ForeignKey(Equipment, on_delete=models.SET_NULL, null=True)
    mechanic = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='my_tasks')
    master = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, related_name='created_tasks')
    
    start_time = models.DateTimeField()
    deadline = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True) 
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Дата изменения")

    work_description = models.TextField(blank=True, null=True, verbose_name="Описание работ")
    materials_used = models.CharField(max_length=255, blank=True, null=True, verbose_name="Материалы")
    
    class Meta:
        db_table = 'tasks'

# --- АКТЫ ВЫПОЛНЕННЫХ РАБОТ ---
class Act(models.Model):
    task = models.OneToOneField(Task, on_delete=models.CASCADE, related_name='act')
    work_description = models.TextField()  
    materials_used = models.TextField(blank=True, null=True)  
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'acts'

# --- УВЕДОМЛЕНИЯ ---
class Notification(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)

    class Meta:
        db_table = 'notifications'
        ordering = ['-created_at']
class TaskEquipment(models.Model):
    task = models.ForeignKey(Task, on_delete=models.CASCADE) # Связь с задачей
    equipment = models.ForeignKey(Equipment, on_delete=models.CASCADE) # Связь с прибором
    quantity = models.IntegerField(default=1)

    def __str__(self):
        return f"{self.equipment.name} ({self.quantity} шт) для задачи {self.task.id}"
