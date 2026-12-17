from django.urls import include, path
from rest_framework.routers import SimpleRouter
from rest_framework_simplejwt.views import TokenRefreshView
from . import api

router = SimpleRouter()
router.register("categories", api.Categories, basename="category")
router.register("items", api.Items, basename="item")
urlpatterns = [
    path("auth/register/", api.Register.as_view()),
    path("auth/login/", api.Login.as_view()),
    path("auth/refresh/", TokenRefreshView.as_view()),
    path("auth/me/", api.Me.as_view()),
    path("restaurants/<uuid:rid>/", api.RestaurantDetail.as_view()),
    path("restaurants/<uuid:rid>/", include(router.urls)),
]
