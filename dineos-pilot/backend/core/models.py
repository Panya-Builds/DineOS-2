import secrets, uuid
from django.contrib.auth.models import AbstractUser
from django.db import models as m
from django.db.models import Q

def qr_token():
    return secrets.token_urlsafe(24)

class User(AbstractUser):  # platform super admin = is_superuser
    email = m.EmailField(unique=True)

class Restaurant(m.Model):
    id = m.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = m.CharField(max_length=120)
    address = m.TextField(blank=True)
    phone = m.CharField(max_length=30, blank=True)
    currency = m.CharField(max_length=3, default="INR")
    timezone = m.CharField(max_length=50, default="Asia/Kolkata")
    theme_color = m.CharField(max_length=7, default="#0f766e")
    welcome_message = m.CharField(max_length=200, blank=True)
    logo = m.URLField(blank=True)
    cover_image = m.URLField(blank=True)
    created_at = m.DateTimeField(auto_now_add=True)

class Membership(m.Model):
    class Role(m.TextChoices):
        OWNER = "owner"; MANAGER = "manager"; RECEPTION = "reception"; KITCHEN = "kitchen"; WAITER = "waiter"
    user = m.ForeignKey(User, m.CASCADE)
    restaurant = m.ForeignKey(Restaurant, m.CASCADE)
    role = m.CharField(max_length=10, choices=Role.choices)
    class Meta:
        constraints = [m.UniqueConstraint(fields=["user", "restaurant"], name="one_role")]

class Owned(m.Model):
    restaurant = m.ForeignKey(Restaurant, m.CASCADE)
    created_at = m.DateTimeField(auto_now_add=True)
    class Meta:
        abstract = True

class MenuCategory(Owned):
    name = m.CharField(max_length=80)
    position = m.PositiveIntegerField(default=0)
    class Meta:
        constraints = [m.UniqueConstraint(fields=["restaurant", "name"], name="category_name")]

class MenuItem(Owned):
    category = m.ForeignKey(MenuCategory, m.PROTECT)
    name = m.CharField(max_length=120)
    description = m.TextField(blank=True)
    price = m.DecimalField(max_digits=10, decimal_places=2)
    image = m.URLField(blank=True)
    is_veg = m.BooleanField()
    is_available = m.BooleanField(default=True)
    class Meta:
        constraints = [m.CheckConstraint(condition=Q(price__gte=0), name="price_positive")]

class RestaurantTable(Owned):
    number = m.CharField(max_length=10)
    token = m.CharField(max_length=43, unique=True, default=qr_token)  # opaque, rotatable
    is_active = m.BooleanField(default=True)
    class Meta:
        constraints = [m.UniqueConstraint(fields=["restaurant", "number"], name="table_number")]

class Order(Owned):
    class Status(m.TextChoices):
        NEW = "new"; ACCEPTED = "accepted"; PREPARING = "preparing"; READY = "ready"
        SERVED = "served"; REJECTED = "rejected"; CANCELLED = "cancelled"
    table = m.ForeignKey(RestaurantTable, m.PROTECT)
    number = m.PositiveIntegerField()
    idempotency_key = m.UUIDField()
    status = m.CharField(max_length=10, choices=Status.choices, default=Status.NEW)
    total = m.DecimalField(max_digits=10, decimal_places=2)
    reason = m.CharField(max_length=200, blank=True)
    class Meta:
        constraints = [m.UniqueConstraint(fields=["restaurant", "number"], name="order_number"),
                       m.UniqueConstraint(fields=["restaurant", "idempotency_key"], name="order_once")]
        indexes = [m.Index(fields=["restaurant", "status", "created_at"])]

class OrderItem(m.Model):
    order = m.ForeignKey(Order, m.CASCADE, related_name="items")
    menu_item = m.ForeignKey(MenuItem, m.PROTECT)
    name = m.CharField(max_length=120)  # snapshot
    unit_price = m.DecimalField(max_digits=10, decimal_places=2)  # snapshot
    quantity = m.PositiveSmallIntegerField()
    note = m.CharField(max_length=200, blank=True)

class OrderStatusHistory(m.Model):
    order = m.ForeignKey(Order, m.CASCADE, related_name="history")
    status = m.CharField(max_length=10, choices=Order.Status.choices)
    changed_by = m.ForeignKey(User, m.SET_NULL, null=True)
    at = m.DateTimeField(auto_now_add=True)

class WaiterRequest(Owned):
    table = m.ForeignKey(RestaurantTable, m.CASCADE)
    kind = m.CharField(max_length=6, choices=[("call", "Call"), ("bill", "Bill")])
    status = m.CharField(max_length=10, default="pending",
        choices=[(s, s) for s in ("pending", "accepted", "completed")])
    class Meta:
        constraints = [m.UniqueConstraint(fields=["table", "kind"],
                       condition=~Q(status="completed"), name="one_open_request")]

class Payment(Owned):
    order = m.OneToOneField(Order, m.PROTECT)
    amount = m.DecimalField(max_digits=10, decimal_places=2)
    method = m.CharField(max_length=20, blank=True)
    paid = m.BooleanField(default=False)

class AuditLog(Owned):
    actor = m.ForeignKey(User, m.SET_NULL, null=True)
    action = m.CharField(max_length=60)
    detail = m.JSONField(default=dict)

class Invite(Owned):
    email = m.EmailField()
    role = m.CharField(max_length=10, choices=Membership.Role.choices)
    token_hash = m.CharField(max_length=64, unique=True)
    accepted_at = m.DateTimeField(null=True)
