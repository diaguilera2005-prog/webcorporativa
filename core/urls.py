from django.urls import path
from . import views

urlpatterns = [
    path("", views.inicio, name="inicio"),
    path("nosotros/", views.nosotros, name="nosotros"),
    path("documentos/", views.documentos, name="documentos"),
    path("contacto/", views.contacto, name="contacto"),
    path("api/chat/", views.chat_empresa, name="chat_empresa"),
]
