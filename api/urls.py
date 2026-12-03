from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'users', views.UserViewSet)
router.register(r'categories', views.CategoryViewSet)
router.register(r'tags', views.TagViewSet)
router.register(r'products', views.ProductViewSet)
router.register(r'cart', views.CartViewSet)
router.register(r'orders', views.OrderViewSet)
router.register(r'payments', views.PaymentViewSet)
router.register(r'banks', views.BankViewSet)
router.register(r'messages', views.MessageViewSet)

urlpatterns = [
    path(
        'assistant/chat/',
        views.GroqAssistantView.as_view(),
        name='groq-assistant',
    ),
    path(
        'payments/chapa/initialize/',
        views.ChapaPaymentInitializeView.as_view(),
        name='chapa-initialize',
    ),
    path(
        'payments/chapa/verify/',
        views.ChapaPaymentVerifyView.as_view(),
        name='chapa-verify',
    ),
    path(
        'payments/chapa/callback/',
        views.ChapaPaymentCallbackView.as_view(),
        name='chapa-callback',
    ),
    path('', include(router.urls)),
    path('admin/dashboard/', views.AdminDashboardView.as_view(), name='admin-dashboard'),
    path('system/status/', views.SystemStatusView.as_view(), name='system-status'),
    path('auth/', include('rest_framework.urls')),
]