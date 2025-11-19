# app/routes/mentorship/search.py
from fastapi import APIRouter, Query, Depends
from typing import Optional
from app.services.es_client import search
from app.config import settings

router = APIRouter(tags=["Search"])

@router.get("/mentors")
def search_mentors(
    q: Optional[str] = Query(None, description="Fulltext query"),
    specialization: Optional[str] = Query(None),
    min_experience: Optional[int] = Query(None),
    max_price: Optional[float] = Query(None),
    location: Optional[str] = Query(None),
    page: int = 1,
    size: int = 10
):
    must = []
    if q:
        must.append({"multi_match": {"query": q, "fields": ["name^3","bio","skills","services.description"]}})
    if specialization:
        must.append({"term": {"specializations": specialization}})
    if min_experience is not None:
        must.append({"range": {"experience_years": {"gte": min_experience}}})
    # price filter uses nested services
    if max_price is not None:
        must.append({"nested": {"path": "services", "query": {"range": {"services.price": {"lte": max_price}}}}})
    if location:
        must.append({"match": {"location": location}})

    query = {"bool": {"must": must}} if must else {"match_all": {}}

    from_ = (page - 1) * size
    res = search("mentors", query, from_=from_, size=size)
    hits = res.get("hits", {}).get("hits", [])
    results = [h["_source"] for h in hits]
    total = res.get("hits", {}).get("total", {}).get("value", 0)
    return {"total": total, "page": page, "size": size, "results": results}
