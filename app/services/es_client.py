# app/services/es_client.py
from elasticsearch import Elasticsearch, NotFoundError
from app.config import settings

es = Elasticsearch(settings.ELASTICSEARCH_URL)

def ensure_index(index_name: str, mapping: dict):
    if not es.indices.exists(index=index_name):
        es.indices.create(index=index_name, body=mapping)
        return True
    return False

def index_doc(index_name: str, id: str, doc: dict):
    return es.index(index=index_name, id=id, document=doc)

def delete_doc(index_name: str, id: str):
    try:
        return es.delete(index=index_name, id=id)
    except NotFoundError:
        return None

def search(index_name: str, query: dict, from_: int = 0, size: int = 10):
    return es.search(index=index_name, query=query, from_=from_, size=size)
