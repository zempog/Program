from django.contrib.auth.backends import ModelBackend
from core.models import User

class PlainTextBackend(ModelBackend):
    def authenticate(self, request, username=None, password=None, **kwargs):
        try:
            # Ищем человека по логину
            user = User.objects.get(username=username)
            # Прямое сравнение строк: пароль из БД == пароль из формы входа
            if user.password == password:
                return user
        except User.DoesNotExist:
            return None
        return None

    def get_user(self, user_id):
        try:
            return User.objects.get(pk=user_id)
        except User.DoesNotExist:
            return None