from django.urls import include, path
from rest_framework.routers import SimpleRouter
from rest_framework_simplejwt.views import TokenRefreshView
from . import api

router = SimpleRouter()
router.register("categories", api.Categories, basename="category")
router.register("items", api.Items, basename="item")
router.register("tables", api.Tables, basename="table")
router.register("staff", api.Staff, basename="staff")
urlpatterns = [
    path("auth/accept-invite/", api.AcceptInvite.as_view()),
    path("public/tables/<str:token>/", api.PublicTable.as_view()),
    path("restaurants/<uuid:rid>/invites/", api.Invites.as_view()),
    path("restaurants/<uuid:rid>/onboarding/", api.Onboarding.as_view()),
    path("auth/register/", api.Register.as_view()),
    path("auth/login/", api.Login.as_view()),
    path("auth/refresh/", TokenRefreshView.as_view()),
    path("auth/me/", api.Me.as_view()),
    path("restaurants/<uuid:rid>/", api.RestaurantDetail.as_view()),
    path("restaurants/<uuid:rid>/", include(router.urls)),
]
