import secrets
from django.conf import settings
from django.core.management.base import BaseCommand
from core.models import *

class Command(BaseCommand):
    def handle(self, *a, **k):
        if User.objects.filter(email="owner@demo.test").exists():
            return self.stdout.write("Demo already exists.")
        pw = secrets.token_urlsafe(9)
        u = User.objects.create_user("owner@demo.test", "owner@demo.test", pw)
        r = Restaurant.objects.create(name="Demo Restaurant")
        Membership.objects.create(user=u, restaurant=r, role="owner")
        c = MenuCategory.objects.create(restaurant=r, name="Mains")
        for name, price, veg in [("Paneer Tikka", 220, True), ("Dal Tadka", 180, True), ("Chicken Biryani", 280, False)]:
            MenuItem.objects.create(restaurant=r, category=c, name=name, price=price, is_veg=veg)
        t = RestaurantTable.objects.create(restaurant=r, number="1")
        self.stdout.write(f"Menu: {settings.FRONTEND_URL}/t/{t.token}\nStaff: owner@demo.test / {pw}")
