from pymongo import MongoClient
from neo4j import GraphDatabase

def sync_formations():
    db = MongoClient("mongodb://localhost:27017")["parcours"]
    driver = GraphDatabase.driver("bolt://localhost:7687", auth=("neo4j", "motdepasse123"))

    with driver.session() as s:
        for f in db.formations.find():
            code = f["_id"]
            s.run(
                "MERGE (f:Formation {code: $code}) "
                "SET f.titre = $titre, f.duree_h = $duree",
                code=code, titre=f["titre"], duree=f["duree_h"]
            )
            # Nettoyage des anciennes relations pour garantir l'idempotence
            s.run(
                "MATCH (:Formation {code: $code})-[r:ENSEIGNE|REQUIERT]->() DELETE r",
                code=code
            )
            for r in f.get("requiert", []):
                s.run(
                    "MATCH (f:Formation {code: $code}) "
                    "MERGE (c:Competence {code: $c}) "
                    "MERGE (f)-[x:REQUIERT]->(c) SET x.niveau_min = $n",
                    code=code, c=r["competence"], n=r["niveau_min"]
                )
            for e in f.get("enseigne", []):
                s.run(
                    "MATCH (f:Formation {code: $code}) "
                    "MERGE (c:Competence {code: $c}) "
                    "MERGE (f)-[x:ENSEIGNE]->(c) SET x.niveau = $n",
                    code=code, c=e["competence"], n=e["niveau"]
                )

    driver.close()
    print("Synchronisation des formations terminée.")

if __name__ == "__main__":
    sync_formations()
