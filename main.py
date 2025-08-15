import logging
from scholarly import scholarly
import time
from typing import Dict, List, Optional, Union
from requests.exceptions import RequestException

# Configuración avanzada de logging
logging.basicConfig(
    level=logging.DEBUG,  # DEBUG para ver más detalle
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.FileHandler("scholar_analysis.log", mode="w", encoding="utf-8"),
        logging.StreamHandler()
    ]
)

MAX_RETRIES = 3
REQUEST_DELAY = 2  # segundos
MAX_PUBS_DEFAULT = 20  # límite por defecto para evitar bloqueos

def get_author_by_id(author_id: str) -> Optional[Dict]:
    logging.info(f"🔍 Buscando autor con ID: {author_id}")
    
    for attempt in range(MAX_RETRIES):
        try:
            author = scholarly.search_author_id(author_id)
            logging.debug("📄 Autor encontrado, solicitando datos completos...")
            author = scholarly.fill(author, sections=['basics', 'indices', 'publications', 'coauthors'])
            logging.info("✅ Información del autor cargada correctamente.")
            return author

        except RequestException as e:
            logging.warning(f"⚠️ Error de conexión (intento {attempt + 1}): {e}")
            if attempt == MAX_RETRIES - 1:
                logging.error("❌ Fallo tras múltiples intentos.")
                return None
            time.sleep(REQUEST_DELAY * (attempt + 1))

        except KeyError as e:
            logging.error(f"❌ Clave faltante en datos del autor: {e}")
            return None

        except Exception as e:
            logging.error(f"❌ Error inesperado al obtener el autor: {e}", exc_info=True)
            return None

def get_basic_info(author: Dict) -> Dict[str, Union[str, int, None]]:
    logging.info("📊 Extrayendo información básica del autor...")
    
    if not author or not isinstance(author, dict):
        logging.warning("⚠️ Datos de autor no válidos.")
        return {k: None for k in ["name", "affiliation", "h_index", "i10_index", "total_citations_reported", "interests", "coauthors_count"]}
    
    info = {
        "name": author.get('name'),
        "affiliation": author.get('affiliation'),
        "h_index": author.get('hindex'),
        "i10_index": author.get('i10index'),
        "total_citations_reported": author.get('citedby'),
        "interests": author.get('interests', []),
        "coauthors_count": len(author.get('coauthors', []))
    }
    
    logging.info(f"ℹ️ Datos básicos: {info}")
    return info

def get_publications_info(author: Dict, limit: int = MAX_PUBS_DEFAULT) -> List[Dict[str, Union[str, int]]]:
    logging.info(f"📚 Extrayendo publicaciones (máx {limit})...")
    
    if not author or not isinstance(author, dict) or 'publications' not in author:
        logging.warning("⚠️ No hay publicaciones.")
        return []
    
    pubs = []
    for idx, pub in enumerate(author['publications'][:limit]):
        try:
            pub_info = pub.get('bib', {})
            year_raw = pub_info.get('year')
            year = int(year_raw) if year_raw and str(year_raw).isdigit() else None
            
            logging.debug(f"🔄 Procesando publicación {idx + 1}/{min(limit, len(author['publications']))}: {pub_info.get('title', 'Sin título')} ({year})")

            pub_full = scholarly.fill(pub)
            
            pub_data = {
                "title": pub_info.get('title', 'Sin título'),
                "year": year,
                "citations": pub_full.get('num_citations', 0),
                "authors": pub_info.get('author', ''),
                "venue": pub_info.get('venue', ''),
                "pub_url": pub_full.get('pub_url', '')
            }
            pubs.append(pub_data)

            logging.debug(f"✅ Publicación procesada: {pub_data}")
            time.sleep(REQUEST_DELAY)  # Delay fijo para evitar bloqueos

        except KeyError as e:
            logging.error(f"❌ Clave faltante en publicación {idx + 1}: {e}")
        except Exception as e:
            logging.error(f"❌ Error en publicación {idx + 1}: {e}", exc_info=True)
    
    logging.info(f"📦 Total publicaciones procesadas: {len(pubs)}")
    return pubs

def analyze_publications(publications: List[Dict]) -> Dict:
    logging.info("📈 Analizando publicaciones...")
    if not publications:
        return {"total": 0, "total_citations_computed": 0, "avg_citations": 0, "by_year": {}, "top_publications": []}
    
    total_citations = sum(pub.get('citations', 0) for pub in publications)
    avg_citations = total_citations / len(publications) if publications else 0
    
    by_year = {}
    for pub in publications:
        y = pub.get('year')
        if y:
            by_year[y] = by_year.get(y, 0) + 1
    
    top_pubs = sorted(publications, key=lambda x: x.get('citations', 0), reverse=True)[:5]
    
    stats = {
        "total": len(publications),
        "total_citations_computed": total_citations,
        "avg_citations": round(avg_citations, 2),
        "by_year": dict(sorted(by_year.items())),
        "top_publications": top_pubs
    }
    
    logging.info(f"📊 Análisis completado: {stats}")
    return stats

def save_results_to_file(data: Dict, filename: str = "scholar_results.json"):
    import json
    try:
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        logging.info(f"💾 Resultados guardados en {filename}")
    except Exception as e:
        logging.error(f"❌ Error guardando resultados: {e}", exc_info=True)

if __name__ == "__main__":
    try:
        author_id = "yyxVtqgAAAAJ"
        
        start_time = time.time()
        logging.info("🚀 Inicio del proceso de extracción de datos de Google Scholar")

        author_data = get_author_by_id(author_id)
        if not author_data:
            raise ValueError("No se pudo obtener datos del autor")

        results = {
            "basic_info": get_basic_info(author_data),
            "publications": get_publications_info(author_data, limit=MAX_PUBS_DEFAULT)
        }
        results["analysis"] = analyze_publications(results["publications"])

        logging.info("📋 Resumen:")
        logging.info(f"  Nombre: {results['basic_info']['name']}")
        logging.info(f"  Afiliación: {results['basic_info']['affiliation']}")
        logging.info(f"  h-index: {results['basic_info']['h_index']}")
        logging.info(f"  Publicaciones procesadas: {results['analysis']['total']}")
        logging.info(f"  Total citas reportadas: {results['basic_info']['total_citations_reported']}")
        logging.info(f"  Total citas calculadas: {results['analysis']['total_citations_computed']}")
        logging.info(f"  Promedio citas por publicación: {results['analysis']['avg_citations']}")

        save_results_to_file(results)

        elapsed = round(time.time() - start_time, 2)
        logging.info(f"⏱ Proceso completado en {elapsed} segundos.")

    except Exception as e:
        logging.error(f"❌ Error en el proceso principal: {e}", exc_info=True)
