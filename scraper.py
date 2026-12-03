import re
import time
from datetime import datetime, timezone
import requests
from bs4 import BeautifulSoup
from feedgen.feed import FeedGenerator

# --- CONFIGURACIÓN ---
PAGINAS = 20          # Número de páginas del listado a recorrer
NOTA_MINIMA = 8.0     # Nota mínima (ej. 8.0 para 8, 9 y 10)
EXCLUIR_GENEROS = [
    'rap', 'hip hop', 'hip-hop', 'reggaeton', 'reguetón',
    'urbana', 'urbano', 'música urbana', 'electrónica',
    'electronica', 'trap', 'techno', 'house'
]
# ---------------------

fg = FeedGenerator()
fg.title('MondoSonoro - Discos Seleccionados')
fg.link(href='https://www.mondosonoro.com/criticas/discos-musica/', rel='alternate')
fg.description('Críticas de discos filtradas por nota y excluyendo géneros no deseados')
fg.language('es')

headers = {
    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    'Accept-Language': 'es-ES,es;q=0.9'
}

urls_vistas = set()

for page in range(1, PAGINAS + 1):
    url = 'https://www.mondosonoro.com/criticas/discos-musica/' if page == 1 else f'https://www.mondosonoro.com/criticas/discos-musica/page/{page}/'
    resp = requests.get(url, headers=headers, timeout=15)
    if resp.status_code != 200:
        break

    soup = BeautifulSoup(resp.text, 'html.parser')

    # Buscamos cada tarjeta de crítica (en MondoSonoro suelen ser <article> o bloques con clase post/item)
    tarjetas = soup.find_all('article')
    if not tarjetas:
        tarjetas = soup.find_all('div', class_=re.compile(r'(post|item|card|critica|entry)', re.I))

    for tarjeta in tarjetas:
        texto_tarjeta = tarjeta.get_text(" ", strip=True)
        match_nota = re.search(r'(\d+(?:[.,]\d+)?)\s*/\s*10', texto_tarjeta)
        if not match_nota:
            continue

        nota = float(match_nota.group(1).replace(',', '.'))
        if nota < NOTA_MINIMA:
            continue

        # Buscar el enlace principal de la reseña dentro de esa tarjeta
        enlace_critica = None
        for a in tarjeta.find_all('a', href=True):
            h = a['href']
            if '/criticas/discos-musica/' in h and h.rstrip('/') != 'https://www.mondosonoro.com/criticas/discos-musica' and '/page/' not in h:
                enlace_critica = a
                break

        if not enlace_critica:
            continue

        href = enlace_critica['href']
        if href in urls_vistas:
            continue

        # Extraer textos limpios de la tarjeta para separar Artista y Disco
        lineas = [t.strip() for t in tarjeta.stripped_strings if '/10' not in t and '★' not in t and len(t.strip()) > 1]
        if len(lineas) >= 2:
            titulo_completo = f"{lineas[0]} - {lineas[1]}"
        elif len(lineas) == 1:
            titulo_completo = lineas[0]
        else:
            continue

        urls_vistas.add(href)

        # Comprobar etiquetas y ficha técnica dentro del artículo
        es_excluido = False
        if EXCLUIR_GENEROS:
            try:
                resp_art = requests.get(href, headers=headers, timeout=15)
                soup_art = BeautifulSoup(resp_art.text, 'html.parser')

                tags_y_ficha = []
                for a_tag in soup_art.find_all('a', href=True):
                    if any(k in a_tag['href'] for k in ['/tag/', '/estilo/', '/genero/', '/etiqueta/']):
                        tags_y_ficha.append(a_tag.get_text(strip=True).lower())

                for elem in soup_art.find_all(['p', 'li', 'div', 'span']):
                    txt = elem.get_text(" ", strip=True)
                    if txt.lower().startswith(('estilo:', 'género:', 'genero:')):
                        tags_y_ficha.append(txt.lower())

                texto_metadatos = " | ".join(tags_y_ficha)
                es_excluido = any(ex.lower() in texto_metadatos for ex in EXCLUIR_GENEROS)
                time.sleep(0.5)
            except Exception:
                es_excluido = False

        if not es_excluido:
            img = tarjeta.find('img')
            img_url = None
            if img:
                img_url = img.get('data-src') or img.get('src')

            fe = fg.add_entry()
            fe.id(href)
            fe.title(f"{titulo_completo} [{nota}/10]")
            fe.link(href=href)

            desc = f"Puntuación MondoSonoro: {nota}/10"
            if img_url:
                desc += f'<br><img src="{img_url}" />'
            fe.description(desc)
            fe.pubDate(datetime.now(timezone.utc))

    time.sleep(1)

fg.rss_file('feed.xml')
