from datetime import timedelta
from django.db import transaction
from django.db.models import Avg, Count, Max, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, serializers as s
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from .api import TenantRole, Role, MANAGERS
from .models import *

FLOW = {"new": ["accepted", "rejected"], "accepted": ["preparing", "cancelled"],
        "preparing": ["ready", "cancelled"], "ready": ["served", "cancelled"]}
MAY = {"kitchen": ["accepted", "preparing", "ready"], "waiter": ["served"],
       "reception": ["accepted", "rejected", "cancelled", "served"]}

def allowed(role, status):
    return [x for x in FLOW.get(status, []) if role in MANAGERS or x in MAY.get(role, [])]

def role_of(user, rid):
    return Membership.objects.get(user=user, restaurant_id=rid).role

def data(o, role=None):
    return {"id": o.id, "number": o.number, "table": o.table.number, "status": o.status,
            "total": str(o.total), "reason": o.reason, "created_at": o.created_at,
            "actions": allowed(role, o.status),
            "items": list(o.items.values("name", "quantity", "note"))}

def table_for(token):
    return get_object_or_404(RestaurantTable, token=token, is_active=True)

class Public(generics.GenericAPIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "public"

class Line(s.Serializer):
    item = s.IntegerField()
    quantity = s.IntegerField(min_value=1, max_value=50)
    note = s.CharField(max_length=200, allow_blank=True, default="")

class PlaceOrder(Public):
    class serializer_class(s.Serializer):
        key = s.UUIDField()
        lines = Line(many=True, allow_empty=False, max_length=50)

    @transaction.atomic
    def post(self, request, token):
        t = table_for(token)
        Restaurant.objects.select_for_update().get(pk=t.restaurant_id)  # safe numbering
        x = self.get_serializer(data=request.data)
        x.is_valid(raise_exception=True)
        key, lines = x.validated_data["key"], x.validated_data["lines"]
        mine = Order.objects.filter(restaurant_id=t.restaurant_id)
        old = mine.filter(idempotency_key=key, table=t).first()
        if old:
            return Response(data(old))
        menu = MenuItem.objects.filter(restaurant_id=t.restaurant_id, is_available=True).in_bulk(
            [l["item"] for l in lines])
        if any(l["item"] not in menu for l in lines):
            raise ValidationError("Something in your cart is no longer available.")
        o = Order.objects.create(restaurant_id=t.restaurant_id, table=t, idempotency_key=key,
            number=(mine.aggregate(n=Max("number"))["n"] or 0) + 1,
            total=sum(menu[l["item"]].price * l["quantity"] for l in lines))
        OrderItem.objects.bulk_create([OrderItem(order=o, menu_item=menu[l["item"]],
            name=menu[l["item"]].name, unit_price=menu[l["item"]].price,
            quantity=l["quantity"], note=l["note"]) for l in lines])
        OrderStatusHistory.objects.create(order=o, status=o.status)
        return Response(data(o), status=201)

class Track(Public):
    def get(self, request, token, key):
        return Response(data(get_object_or_404(Order, table=table_for(token), idempotency_key=key)))

class Ask(Public):
    @transaction.atomic
    def post(self, request, token):
        t = RestaurantTable.objects.select_for_update().get(pk=table_for(token).pk)
        kind = request.data.get("kind")
        if kind not in ("call", "bill"):
            raise ValidationError("Unknown request.")
        q = WaiterRequest.objects.filter(table=t, kind=kind).exclude(status="completed")
        if not q.exists():
            WaiterRequest.objects.create(restaurant_id=t.restaurant_id, table=t, kind=kind)
        return Response({"ok": True})

class Staffed(generics.GenericAPIView):
    permission_classes = [TenantRole]
    read_roles = write_roles = Role.values

class Board(Staffed):
    def get(self, request, rid):
        role = role_of(request.user, rid)
        orders = Order.objects.filter(restaurant_id=rid, status__in=FLOW).select_related("table").order_by("created_at")
        asks = [] if role == "kitchen" else list(WaiterRequest.objects.filter(restaurant_id=rid)
            .exclude(status="completed").values("id", "kind", "table__number"))
        return Response({"orders": [data(o, role) for o in orders], "requests": asks})

class SetStatus(Staffed):
    @transaction.atomic
    def post(self, request, rid, pk):
        o = get_object_or_404(Order.objects.select_for_update(), restaurant_id=rid, pk=pk)
        new, reason = request.data.get("status"), str(request.data.get("reason", ""))[:200]
        if new not in allowed(role_of(request.user, rid), o.status):
            raise ValidationError("That change is not allowed.")
        if new in ("rejected", "cancelled") and not reason:
            raise ValidationError("A reason is required.")
        o.status, o.reason = new, reason
        o.save(update_fields=["status", "reason"])
        OrderStatusHistory.objects.create(order=o, status=new, changed_by=request.user)
        return Response({"status": new})

class Done(Staffed):
    def post(self, request, rid, pk):
        if role_of(request.user, rid) == "kitchen":
            raise PermissionDenied()
        r = get_object_or_404(WaiterRequest, restaurant_id=rid, pk=pk)
        r.status = "completed"
        r.save(update_fields=["status"])
        return Response({"ok": True})

class Analytics(Staffed):
    read_roles = MANAGERS
    def get(self, request, rid):
        days = request.GET.get("days", "7")
        days = min(int(days), 365) if days.isdecimal() else 7
        q = Order.objects.filter(restaurant_id=rid, created_at__gte=timezone.now() - timedelta(days=days))
        sold = q.filter(status="served")
        t = sold.aggregate(sales=Sum("total"), average=Avg("total"), orders=Count("id"))
        return Response({"orders": t["orders"], "sales": str(t["sales"] or 0),
            "average": str(round(t["average"] or 0, 2)),
            "top": list(OrderItem.objects.filter(order__in=sold).values("name")
                        .annotate(qty=Sum("quantity")).order_by("-qty")[:5]),
            "statuses": list(q.values("status").annotate(n=Count("id")))})
