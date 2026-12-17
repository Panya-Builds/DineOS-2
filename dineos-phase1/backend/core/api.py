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
