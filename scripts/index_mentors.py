from elasticsearch import helpers
from app.services.es_client import es
from app.db.database import SessionLocal
from app.db.models.models import Mentor
from app.services.mentor_indexer import _mentor_doc

def bulk_index():
    db = SessionLocal()
    try:
        mentors = db.query(Mentor).all()
        actions = []
        for m in mentors:
            doc = _mentor_doc(m, db)
            actions.append({"_op_type": "index", "_index": "mentors", "_id": doc["id"], "_source": doc})
        helpers.bulk(es, actions)
        print("Indexed", len(actions))
    finally:
        db.close()

if __name__ == "__main__":
    bulk_index()
