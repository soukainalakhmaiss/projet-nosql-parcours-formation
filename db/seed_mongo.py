import json
from pathlib import Path
from pymongo import MongoClient

db = MongoClient("mongodb://localhost:27017")["parcours"]

def load_collection(name: str, filename: str):
    path = Path("data") / filename
    if not path.exists():
        print(f"Fichier ignoré (absent) : {path}")
        return
    with open(path, "r", encoding="utf-8") as f:
        docs = json.load(f)
    for doc in docs:
        db[name].replace_one({"_id": doc["_id"]}, doc, upsert=True)
    print(f"{len(docs)} documents chargés dans '{name}'.")

if __name__ == "__main__":
    load_collection("formations", "formations.json")
    load_collection("metiers", "metiers.json")
    load_collection("etudiants", "etudiants.json")
