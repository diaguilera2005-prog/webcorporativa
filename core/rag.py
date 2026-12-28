import re
from pypdf import PdfReader
from .models import DocumentoPDF

INFO_BASE_EMPRESA = [
    ("Sobre Nosotros", "Somos un equipo comprometido con entregar soluciones confiables, atención directa y respaldo documental claro."),
    ("Misión", "Resolver las necesidades de nuestros clientes con calidad, cercanía y soporte continuo."),
    ("Visión", "Consolidarnos como un referente moderno y confiable en nuestro rubro."),
    ("Contacto y Horarios", "Correo: contacto@miempresa.cl. Horario de atención: Lunes a viernes de 09:00 a 18:00."),
]

def _tokenizar(texto: str) -> set[str]:
    palabras = re.findall(r"[a-záéíóúñ0-9]{3,}", texto.lower())
    return set(palabras)

def _trocear(texto: str, tamano: int = 700, solape: int = 120) -> list[str]:
    limpio = re.sub(r"\s+", " ", texto).strip()
    if not limpio:
        return []
    fragmentos = []
    inicio = 0
    while inicio < len(limpio):
        fin = inicio + tamano
        fragmentos.append(limpio[inicio:fin])
        inicio += max(1, tamano - solape)
    return fragmentos

def obtener_fragmentos_empresa() -> list[tuple[str, str]]:
    chunks = list(INFO_BASE_EMPRESA)

    for doc in DocumentoPDF.objects.all().order_by("-fecha_subida"):
        if doc.descripcion:
            chunks.append((f"PDF: {doc.titulo} (descripción)", doc.descripcion))
        try:
            reader = PdfReader(doc.archivo.path)
            texto_pdf = "\n".join((page.extract_text() or "") for page in reader.pages)
            for idx, trozo in enumerate(_trocear(texto_pdf), start=1):
                chunks.append((f"PDF: {doc.titulo} [parte {idx}]", trozo))
        except Exception as exc:
            chunks.append((f"PDF: {doc.titulo} [aviso]", f"No se pudo leer el archivo ({exc})."))

    return chunks

def recuperar_contexto(pregunta: str, top_k: int = 4) -> str:
    tokens_pregunta = _tokenizar(pregunta)
    chunks = obtener_fragmentos_empresa()
    puntuados = []

    for fuente, contenido in chunks:
        tokens_chunk = _tokenizar(contenido)
        coincidencias = len(tokens_pregunta & tokens_chunk)
        # Pequeño bonus si coincide una palabra del título/fuente
        coincidencias += len(tokens_pregunta & _tokenizar(fuente))
        if coincidencias > 0:
            puntuados.append((coincidencias, fuente, contenido))

    puntuados.sort(key=lambda item: item[0], reverse=True)
    seleccion = puntuados[:top_k]

    if not seleccion:
        seleccion = [(0, fuente, contenido) for fuente, contenido in chunks[:2]]

    return "\n\n".join(
        f"[{fuente}]\n{contenido}" for _, fuente, contenido in seleccion
    )
