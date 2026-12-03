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
    'rap',
    'hip hop',
    'hip-hop',
    'reggaeton',
    'reguetón',
    'urbana',
    'urbano',
    'música urbana',
    'electrónica',
    'electronica',
    'trap',
    'techno',
    'house'
]
# ---------------------

fg = FeedGenerator()
fg.title('MondoSonoro - Discos Seleccionados')
fg.link(href='https://www.mondosonoro.com/criticas/discos-musica/', rel='alternate')
fg.description('Críticas de discos filtradas por nota y excluyendo géneros no deseados')
fg.language('es')

headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
urls_vistas = set()

for page in range(1, PAGINAS + 1):
    url = 'https://www.mondosonoro.com/criticas/discos-musica/' if page == 1 else f'https://www.mondosonoro.com/criticas/discos-musica/page/{page}/'
    resp = requests.get(url, headers=headers, timeout=15)
    if resp.status_code != 200:
        break

    soup = BeautifulSoup(resp.text, 'html.parser')
    for enlace in soup.find_all('a', href=True):
        href = enlace['href']
        if '/criticas/discos-musica/' in href and href != 'https://www.mondosonoro.com/criticas/discos-musica/' and '/page/' not in href:
            if href in urls_vistas:
                continue

            contenedor = enlace.find_parent(['article', 'div'])
            if not contenedor:
                continue

            texto_bloque = contenedor.get_text(" ", strip=True)
            match_nota = re.search(r'(\d+(?:[.,]\d+)?)\s*/\s*10', texto_bloque)
            if not match_nota:
                continue

            nota = float(match_nota.group(1).replace(',', '.'))
            disco = enlace.get_text(strip=True)

            if nota >= NOTA_MINIMA and len(disco) > 1:
                textos_tarjeta = [t.strip() for t in contenedor.stripped_strings if '/10' not in t and '★' not in t]
                artista = textos_tarjeta[0] if len(textos_tarjeta) >= 2 and textos_tarjeta[0] != disco else ""
                titulo_completo = f"{artista} - {disco}" if artista else disco

                urls_vistas.add(href)

                # Comprobar etiquetas y ficha técnica dentro del artículo
                es_excluido = False
                if EXCLUIR_GENEROS:
                    try:
                        resp_art = requests.get(href, headers=headers, timeout=15)
                        soup_art = BeautifulSoup(resp_art.text, 'html.parser')
                        
                        # Extraer solo enlaces de etiquetas/categorías y la ficha técnica (evitando el texto largo)
                        tags_y_ficha = []
                        for a_tag in soup_art.find_all('a', href=True):
                            if '/tag/' in a_tag['href'] or '/estilo/' in a_tag['href'] or '/genero/' in a_tag['href']:
                                tags_y_ficha.append(a_tag.get_text(strip=True).lower())
                        
                        # Buscar también si hay una línea explícita de "Estilo:" en la ficha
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
                    img = contenedor.find('img')
                    img_url = img['src'] if img and img.get('src') else None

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

