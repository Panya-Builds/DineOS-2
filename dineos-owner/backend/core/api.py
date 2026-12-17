from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from django.db.models import ProtectedError
from rest_framework import serializers as s, generics, viewsets
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.permissions import AllowAny, BasePermission, SAFE_METHODS
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.views import TokenObtainPairView
from .models import *

Role = Membership.Role
MANAGERS = [Role.OWNER, Role.MANAGER]

class Register(generics.GenericAPIView):
    class serializer_class(s.Serializer):
        restaurant_name = s.CharField(max_length=120)
        email = s.EmailField(max_length=150)
        password = s.CharField(write_only=True)
        def validate_email(self, v):
            if User.objects.filter(email=v.lower()).exists():
                raise s.ValidationError("Already registered.")
            return v.lower()
        def validate_password(self, v):
            validate_password(v)
            return v
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    @transaction.atomic
    def post(self, request):
        x = self.get_serializer(data=request.data)
        x.is_valid(raise_exception=True)
        d = x.validated_data
        user = User.objects.create_user(d["email"], d["email"], d["password"])
        r = Restaurant.objects.create(name=d["restaurant_name"])
        Membership.objects.create(user=user, restaurant=r, role=Role.OWNER)
        return Response({"restaurant_id": r.id}, status=201)

class Login(TokenObtainPairView):
    class serializer_class(TokenObtainPairSerializer):
        def validate(self, a):
            a["username"] = a["username"].lower()
            return super().validate(a)
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

class Me(generics.GenericAPIView):
    def get(self, request):
        rows = Membership.objects.filter(user=request.user).values("restaurant_id", "restaurant__name", "role")
        return Response({"email": request.user.email, "memberships": list(rows)})

class TenantRole(BasePermission):
    def has_permission(self, request, view):
        if not request.user.is_authenticated:
            return False
        mem = Membership.objects.filter(user=request.user, restaurant_id=view.kwargs["rid"]).first()
        if not mem:
            raise NotFound()  # do not reveal other tenants
        return mem.role in (view.read_roles if request.method in SAFE_METHODS else view.write_roles)

class RestaurantDetail(generics.RetrieveUpdateAPIView):
    class serializer_class(s.ModelSerializer):
        theme_color = s.RegexField(r"^#[0-9a-fA-F]{6}$", required=False)
        class Meta:
            model = Restaurant
            exclude = ["created_at"]
    permission_classes = [TenantRole]
    read_roles = Role.values
    write_roles = [Role.OWNER]
    def get_object(self):
        return Restaurant.objects.get(pk=self.kwargs["rid"])

class TenantViewSet(viewsets.ModelViewSet):
    permission_classes = [TenantRole]
    read_roles = Role.values
    write_roles = MANAGERS
    def get_queryset(self):
        model = self.serializer_class.Meta.model
        return model.objects.filter(restaurant_id=self.kwargs["rid"]).order_by("id")
    def perform_create(self, x):
        x.save(restaurant_id=self.kwargs["rid"])
    def perform_destroy(self, obj):
        try:
            obj.delete()
        except ProtectedError:
            raise ValidationError("In use, so it cannot be deleted.")

class Categories(TenantViewSet):
    class serializer_class(s.ModelSerializer):
        class Meta:
            model = MenuCategory
            fields = ["id", "name", "position"]
        def validate_name(self, v):
            q = MenuCategory.objects.filter(restaurant_id=self.context["view"].kwargs["rid"], name=v)
            if q.exclude(pk=getattr(self.instance, "pk", None)).exists():
                raise s.ValidationError("Category exists.")
            return v

class Items(TenantViewSet):
    class serializer_class(s.ModelSerializer):
        price = s.DecimalField(max_digits=10, decimal_places=2, min_value=0)
        class Meta:
            model = MenuItem
            fields = ["id", "category", "name", "description", "price", "image", "is_veg", "is_available"]
        def get_fields(self):
            f = super().get_fields()
            f["category"].queryset = MenuCategory.objects.filter(
                restaurant_id=self.context["view"].kwargs["rid"])
            return f

import hashlib, io, segno
from datetime import timedelta
from django.conf import settings
from django.core.exceptions import ValidationError as DjangoError
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.decorators import action

def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()

def table_url(t):
    return f"{settings.FRONTEND_URL}/t/{t.token}"

class Tables(TenantViewSet):
    read_roles = [*MANAGERS, Role.RECEPTION]
    class serializer_class(s.ModelSerializer):
        qr_url = s.SerializerMethodField()
        class Meta:
            model = RestaurantTable
            fields = ["id", "number", "is_active", "qr_url"]
        def get_qr_url(self, t):
            return table_url(t)
        def validate_number(self, v):
            q = RestaurantTable.objects.filter(restaurant_id=self.context["view"].kwargs["rid"], number=v)
            if q.exclude(pk=getattr(self.instance, "pk", None)).exists():
                raise s.ValidationError("Table exists.")
            return v

    @action(detail=True)
    def qr(self, request, **kw):
        t = self.get_object()
        out = io.BytesIO()
        segno.make(table_url(t), error="m").save(out, kind="svg", scale=8, border=4, light="white")
        res = HttpResponse(out.getvalue(), content_type="image/svg+xml")
        res["Content-Disposition"] = f'attachment; filename="table-{t.id}.svg"'
        return res

    @action(detail=True, methods=["post"])
    def rotate(self, request, **kw):
        t = self.get_object()
        t.token = qr_token()
        t.save(update_fields=["token"])
        AuditLog.objects.create(restaurant_id=t.restaurant_id, actor=request.user,
                                action="qr_rotated", detail={"table": t.number})
        return Response(self.get_serializer(t).data)

class PublicTable(generics.GenericAPIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "public"
    def get(self, request, token):
        t = get_object_or_404(RestaurantTable.objects.select_related("restaurant"),
                              token=token, is_active=True)
        r = t.restaurant
        return Response({"restaurant": r.name, "table": t.number, "logo": r.logo,
                         "theme_color": r.theme_color, "welcome_message": r.welcome_message, "currency": r.currency,
                         "items": list(MenuItem.objects.filter(restaurant=r, is_available=True).order_by("category__position", "id")
                             .values("id", "name", "description", "price", "is_veg", "image", "category__name"))})

class Invites(generics.GenericAPIView):
    class serializer_class(s.Serializer):
        email = s.EmailField(max_length=150)
        role = s.ChoiceField([c for c in Role.choices if c[0] != "owner"])
    permission_classes = [TenantRole]
    read_roles = write_roles = [Role.OWNER]
    def post(self, request, rid):
        x = self.get_serializer(data=request.data)
        x.is_valid(raise_exception=True)
        token = qr_token()
        Invite.objects.create(restaurant_id=rid, email=x.validated_data["email"].lower(),
                              role=x.validated_data["role"], token_hash=digest(token))
        return Response({"invite_url": f"{settings.FRONTEND_URL}/invite/{token}"}, status=201)

class AcceptInvite(generics.GenericAPIView):
    class serializer_class(s.Serializer):
        token = s.CharField()
        password = s.CharField()
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    @transaction.atomic
    def post(self, request):
        x = self.get_serializer(data=request.data)
        x.is_valid(raise_exception=True)
        d = x.validated_data
        inv = Invite.objects.select_for_update().filter(
            token_hash=digest(d["token"]), accepted_at=None,
            created_at__gt=timezone.now() - timedelta(days=3)).first()
        if not inv:
            raise ValidationError("Invalid or expired invite.")
        user = User.objects.filter(email=inv.email).first()
        if user:
            if not user.check_password(d["password"]):
                raise ValidationError("Enter the password of your existing account.")
        else:
            try:
                validate_password(d["password"])
            except DjangoError as e:
                raise ValidationError({"password": e.messages})
            user = User.objects.create_user(inv.email, inv.email, d["password"])
        Membership.objects.get_or_create(user=user, restaurant_id=inv.restaurant_id,
                                         defaults={"role": inv.role})
        inv.accepted_at = timezone.now()
        inv.save(update_fields=["accepted_at"])
        return Response({"email": user.email}, status=201)

class Staff(TenantViewSet):
    read_roles = write_roles = [Role.OWNER]
    http_method_names = ["get", "delete", "head", "options"]
    class serializer_class(s.ModelSerializer):
        email = s.EmailField(source="user.email")
        class Meta:
            model = Membership
            fields = ["id", "email", "role"]
    def perform_destroy(self, obj):
        if obj.role == Role.OWNER:
            raise ValidationError("The owner cannot be removed.")
        obj.delete()

class Onboarding(generics.GenericAPIView):
    permission_classes = [TenantRole]
    read_roles = write_roles = MANAGERS
    def get(self, request, rid):
        r = Restaurant.objects.get(pk=rid)
        steps = {"profile": bool(r.address and r.phone), "logo": bool(r.logo),
                 "categories": MenuCategory.objects.filter(restaurant=r).exists(),
                 "items": MenuItem.objects.filter(restaurant=r).exists(),
                 "tables": RestaurantTable.objects.filter(restaurant=r).exists(),
                 "staff": Membership.objects.filter(restaurant=r).count() > 1}
        required = ("profile", "categories", "items", "tables")
        return Response({"steps": steps, "complete": all(steps[k] for k in required)})
