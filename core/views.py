import json
import os

import requests
from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_POST

from .models import DocumentoPDF, ImagenGaleria, MensajeContacto
from .rag import recuperar_contexto

SYSTEM_PROMPT = (
    "Eres el asistente virtual de la empresa. Responde SIEMPRE en español, de forma breve y clara. "
    "Usa EXCLUSIVAMENTE la información del CONTEXTO proporcionado. "
    "Si la respuesta no está en el contexto, di exactamente: 'No tengo esa información registrada sobre la empresa.' "
    "No inventes precios, políticas, fechas ni datos externos."
)


@ensure_csrf_cookie
def inicio(request):
    imagenes = ImagenGaleria.objects.all()[:6]
    return render(request, 'core/inicio.html', {'imagenes': imagenes})


def nosotros(request):
    return render(request, 'core/nosotros.html')


def documentos(request):
    pdfs = DocumentoPDF.objects.all().order_by('-fecha_subida')
    return render(request, 'core/documentos.html', {'pdfs': pdfs})


def contacto(request):
    if request.method == 'POST':
        nombre = (request.POST.get('nombre') or '').strip()
        correo = (request.POST.get('correo') or '').strip()
        asunto = (request.POST.get('asunto') or '').strip()
        mensaje = (request.POST.get('mensaje') or '').strip()

        if not all([nombre, correo, asunto, mensaje]):
            messages.error(request, 'Completa todos los campos antes de enviar.')
            return redirect('contacto')

        MensajeContacto.objects.create(
            nombre=nombre,
            correo=correo,
            asunto=asunto,
            mensaje=mensaje,
        )
        messages.success(request, 'Tu mensaje ha sido enviado correctamente.')
        return redirect('contacto')
    return render(request, 'core/contacto.html')


@require_POST
def chat_empresa(request):
    try:
        payload = json.loads(request.body or '{}')
    except json.JSONDecodeError:
        return JsonResponse({'error': 'JSON inválido.'}, status=400)

    pregunta = (payload.get('mensaje') or '').strip()
    if not pregunta:
        return JsonResponse({'error': 'Escribe una pregunta.'}, status=400)

    api_key = os.getenv('LLM_API_KEY', '').strip()
    api_url = os.getenv('LLM_API_URL', 'https://api.openai.com/v1/chat/completions').strip()
    model = os.getenv('LLM_MODEL', 'gpt-4o-mini').strip()

    if not api_key:
        return JsonResponse(
            {'error': 'Falta configurar LLM_API_KEY en el entorno del servidor.'},
            status=500,
        )

    contexto = recuperar_contexto(pregunta, top_k=4)

    try:
        resp = requests.post(
            api_url,
            headers={
                'Authorization': f'Bearer {api_key}',
                'Content-Type': 'application/json',
            },
            json={
                'model': model,
                'temperature': 0.2,
                'messages': [
                    {'role': 'system', 'content': SYSTEM_PROMPT},
                    {
                        'role': 'user',
                        'content': f'CONTEXTO:\n{contexto}\n\nPREGUNTA:\n{pregunta}',
                    },
                ],
            },
            timeout=25,
        )
        resp.raise_for_status()
        data = resp.json()
        respuesta = data['choices'][0]['message']['content'].strip()
        return JsonResponse({'respuesta': respuesta})
    except requests.RequestException:
        return JsonResponse(
            {'error': 'No se pudo consultar el servicio de IA en este momento.'},
            status=502,
        )
