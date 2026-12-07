"""Cuenta de la persona: solo nombre, correo y contraseña con hash (RN-012, D4)."""
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.utils import timezone


def normalizar_correo(correo: str) -> str:
    """El correo se guarda en minúsculas y sin espacios al borde (RF-001)."""
    return (correo or "").strip().lower()


class UsuarioManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, correo, nombre, password=None, **extra):
        correo = normalizar_correo(correo)
        if not correo:
            raise ValueError("La cuenta necesita un correo.")
        usuario = self.model(correo=correo, nombre=nombre, **extra)
        usuario.set_password(password)
        usuario.save(using=self._db)
        return usuario

    def create_superuser(self, correo, nombre, password=None, **extra):
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        return self.create_user(correo, nombre, password, **extra)

    def get_by_natural_key(self, correo):
        return self.get(correo=normalizar_correo(correo))


class Usuario(AbstractBaseUser, PermissionsMixin):
    correo = models.EmailField(unique=True)
    nombre = models.CharField(max_length=120)
    creado = models.DateTimeField(default=timezone.now)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)

    objects = UsuarioManager()

    USERNAME_FIELD = "correo"
    EMAIL_FIELD = "correo"
    REQUIRED_FIELDS = ["nombre"]

    def save(self, *args, **kwargs):
        self.correo = normalizar_correo(self.correo)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.correo
