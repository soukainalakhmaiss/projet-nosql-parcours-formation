import json

from pymongo import MongoClient

db = MongoClient("mongodb://localhost:27017")["parcours"]
with open("data/competences.json", encoding="utf-8") as f:
    for c in json.load(f):
        db.competences.replace_one({"_id": c["_id"]}, c, upsert=True)
print(db.competences.count_documents({}), "compétences")
