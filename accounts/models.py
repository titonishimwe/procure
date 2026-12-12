"""Custom User and BidderProfile models for role-based authentication."""

from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.models import AbstractUser
from django.db import models


class UserManager(BaseUserManager):
    """Custom manager using email as the unique identifier for authentication."""

    use_in_migrations = True

    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError('An email address is required.')
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', False)
        extra_fields.setdefault('is_superuser', False)
        extra_fields.setdefault('role', User.Role.BIDDER)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('role', User.Role.ADMIN)

        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superuser must have is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser must have is_superuser=True.')

        return self._create_user(email, password, **extra_fields)


class User(AbstractUser):
    """Custom user supporting BIDDER, SUPPLIER, and ADMIN roles."""

    class Role(models.TextChoices):
        BIDDER = 'BIDDER', 'Bidder / Tenderer'
        SUPPLIER = 'SUPPLIER', 'Producer / Supplier'
        ADMIN = 'ADMIN', 'Platform Administrator'

    username = None
    email = models.EmailField('email address', unique=True, db_index=True)
    full_name = models.CharField(max_length=150)
    phone_number = models.CharField(max_length=30, blank=True)
    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.BIDDER,
        db_index=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['full_name']

    objects = UserManager()

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.full_name} ({self.email})'

    @property
    def is_bidder(self) -> bool:
        return self.role == self.Role.BIDDER

    @property
    def is_supplier(self) -> bool:
        return self.role == self.Role.SUPPLIER

    @property
    def is_platform_admin(self) -> bool:
        return self.role == self.Role.ADMIN or self.is_superuser


class BidderProfile(models.Model):
    """Extended profile details for Bidder / Tenderer accounts."""

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='bidder_profile',
    )
    organization_name = models.CharField(max_length=200, blank=True)
    phone_number = models.CharField(max_length=30)
    address = models.CharField(max_length=300)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        org = f' - {self.organization_name}' if self.organization_name else ''
        return f'{self.user.full_name}{org}'
