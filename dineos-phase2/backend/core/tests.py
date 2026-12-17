from django.core.cache import cache
from rest_framework.test import APITestCase
from .models import *

class Isolation(APITestCase):
    def make(self, email):
        body = {"restaurant_name": email, "email": email, "password": "Str0ng-pass-123"}
        rid = self.client.post("/api/auth/register/", body).data["restaurant_id"]
        tok = self.client.post("/api/auth/login/", {"username": email, "password": body["password"]}).data["access"]
        return rid, f"Bearer {tok}"

    def setUp(self):
        cache.clear()
        self.a, self.ta = self.make("a@x.com")
        self.b, self.tb = self.make("b@x.com")
        self.cat_b = MenuCategory.objects.create(restaurant_id=self.b, name="Mains")
        self.client.credentials(HTTP_AUTHORIZATION=self.ta)

    def test_other_tenant_hidden(self):
        url = f"/api/restaurants/{self.b}/categories/"
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(url, {"name": "X"}).status_code, 404)
        own = f"/api/restaurants/{self.a}/categories/{self.cat_b.id}/"
        self.assertEqual(self.client.get(own).status_code, 404)

    def test_cannot_use_foreign_category(self):
        r = self.client.post(f"/api/restaurants/{self.a}/items/",
            {"category": self.cat_b.id, "name": "Dal", "price": "100", "is_veg": True})
        self.assertEqual(r.status_code, 400)
        self.assertIn("category", r.data)

    def test_roles_and_anonymous(self):
        Membership.objects.filter(restaurant_id=self.a).update(role="kitchen")
        url = f"/api/restaurants/{self.a}/categories/"
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.client.post(url, {"name": "X"}).status_code, 403)
        self.client.credentials()
        self.assertEqual(self.client.get(url).status_code, 401)

    def test_qr_lifecycle(self):
        base = f"/api/restaurants/{self.a}/tables/"
        t = self.client.post(base, {"number": "1"}, format="json").data
        self.assertEqual(self.client.get(f"{base}{t['id']}/qr/")["Content-Type"], "image/svg+xml")
        public = "/api/public/tables/" + t["qr_url"].rsplit("/", 1)[1] + "/"
        self.assertEqual(self.client.get(public).data["table"], "1")
        self.client.post(f"{base}{t['id']}/rotate/")
        self.assertEqual(self.client.get(public).status_code, 404)
        self.client.credentials(HTTP_AUTHORIZATION=self.tb)
        self.assertEqual(self.client.get(f"{base}{t['id']}/qr/").status_code, 404)

    def test_invite_single_use(self):
        r = self.client.post(f"/api/restaurants/{self.a}/invites/", {"email": "k@x.com", "role": "kitchen"})
        body = {"token": r.data["invite_url"].rsplit("/", 1)[1], "password": "Str0ng-pass-123"}
        self.client.credentials()
        self.assertEqual(self.client.post("/api/auth/accept-invite/", body).status_code, 201)
        self.assertEqual(self.client.post("/api/auth/accept-invite/", body).status_code, 400)
        self.assertEqual(Membership.objects.get(user__email="k@x.com").role, "kitchen")
