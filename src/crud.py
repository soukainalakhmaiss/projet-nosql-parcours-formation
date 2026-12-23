from pymongo import MongoClient
from neo4j import GraphDatabase

MONGO_URI = "mongodb://localhost:27017"
NEO4J_URI = "bolt://localhost:7687"
NEO4J_AUTH = ("neo4j", "motdepasse123")


def _get_mongo():
    return MongoClient(MONGO_URI)["parcours"]


def _get_neo4j():
    return GraphDatabase.driver(NEO4J_URI, auth=NEO4J_AUTH)


# ============================================================
# 1. CRUD FORMATIONS (MongoDB + sync temps réel Neo4j)
# ============================================================

def creer_formation(doc: dict) -> dict:
    """Crée une formation dans MongoDB et la synchronise dans Neo4j."""
    db = _get_mongo()
    db.formations.insert_one(doc)

    driver = _get_neo4j()
    with driver.session() as s:
        s.run(
            """
            MERGE (f:Formation {code: $code})
            SET f.titre = $titre, f.duree_h = $duree, f.cout = $cout, f.niveau = $niveau
            MERGE (d:Domaine {nom: $dom})
            MERGE (f)-[:APPARTIENT_A]->(d)
            """,
            code=doc["_id"],
            titre=doc["titre"],
            duree=doc["duree_h"],
            cout=doc.get("cout", 0),
            niveau=doc.get("niveau", 1),
            dom=doc.get("domaine", "Data Science"),
        )
        for r in doc.get("requiert", []):
            s.run(
                """
                MATCH (f:Formation {code: $code})
                MERGE (c:Competence {code: $c})
                MERGE (f)-[x:REQUIERT]->(c) SET x.niveau_min = $n
                """,
                code=doc["_id"], c=r["competence"], n=r["niveau_min"],
            )
        for e in doc.get("enseigne", []):
            s.run(
                """
                MATCH (f:Formation {code: $code})
                MERGE (c:Competence {code: $c})
                MERGE (f)-[x:ENSEIGNE]->(c) SET x.niveau = $n
                """,
                code=doc["_id"], c=e["competence"], n=e["niveau"],
            )
    driver.close()
    return doc


def lire_formations(filtre: dict | None = None, limite: int = 50) -> list[dict]:
    """Lit les formations depuis MongoDB."""
    db = _get_mongo()
    return list(db.formations.find(filtre or {}).limit(limite))


def lire_formation_par_id(code: str) -> dict | None:
    """Récupère une formation précise par son _id."""
    db = _get_mongo()
    return db.formations.find_one({"_id": code})


def modifier_formation(code: str, mises_a_jour: dict) -> bool:
    """Met à jour une formation dans MongoDB et répercute dans Neo4j."""
    db = _get_mongo()
    res = db.formations.update_one({"_id": code}, {"$set": mises_a_jour})
    if res.matched_count == 0:
        return False

    doc = db.formations.find_one({"_id": code})
    driver = _get_neo4j()
    with driver.session() as s:
        s.run(
            """
            MATCH (f:Formation {code: $code})
            SET f.titre = $titre, f.duree_h = $duree, f.cout = $cout, f.niveau = $niveau
            """,
            code=code,
            titre=doc["titre"],
            duree=doc["duree_h"],
            cout=doc.get("cout", 0),
            niveau=doc.get("niveau", 1),
        )
    driver.close()
    return True


def supprimer_formation(code: str) -> bool:
    """Supprime une formation dans MongoDB et son nœud + relations dans Neo4j."""
    db = _get_mongo()
    res = db.formations.delete_one({"_id": code})
    if res.deleted_count == 0:
        return False

    driver = _get_neo4j()
    with driver.session() as s:
        s.run("MATCH (f:Formation {code: $code}) DETACH DELETE f", code=code)
    driver.close()
    return True


# ============================================================
# 2. CRUD ÉTUDIANTS (MongoDB + sync temps réel Neo4j)
# ============================================================

def creer_etudiant(doc: dict) -> dict:
    """Crée un étudiant dans MongoDB et le synchronise dans Neo4j."""
    db = _get_mongo()
    db.etudiants.insert_one(doc)

    driver = _get_neo4j()
    with driver.session() as s:
        s.run(
            """
            MERGE (e:Etudiant {id: $id})
            SET e.nom = $nom, e.filiere = $filiere
            """,
            id=doc["_id"], nom=doc.get("nom", doc["_id"]), filiere=doc.get("filiere", ""),
        )
        if doc.get("metier_vise"):
            s.run(
                """
                MATCH (e:Etudiant {id: $id})
                MERGE (m:Metier {code: $m})
                MERGE (e)-[:VISE]->(m)
                """,
                id=doc["_id"], m=doc["metier_vise"],
            )
        for c in doc.get("competences", []):
            s.run(
                """
                MATCH (e:Etudiant {id: $id})
                MERGE (comp:Competence {code: $c})
                MERGE (e)-[r:MAITRISE]->(comp) SET r.niveau = $n
                """,
                id=doc["_id"], c=c["competence"], n=c["niveau"],
            )
    driver.close()
    return doc


def lire_etudiants(filtre: dict | None = None, limite: int = 50) -> list[dict]:
    """Lit les étudiants depuis MongoDB."""
    db = _get_mongo()
    return list(db.etudiants.find(filtre or {}).limit(limite))


def modifier_etudiant(eid: str, mises_a_jour: dict) -> bool:
    """Met à jour un étudiant dans MongoDB et répercute dans Neo4j."""
    db = _get_mongo()
    res = db.etudiants.update_one({"_id": eid}, {"$set": mises_a_jour})
    if res.matched_count == 0:
        return False

    doc = db.etudiants.find_one({"_id": eid})
    driver = _get_neo4j()
    with driver.session() as s:
        s.run(
            """
            MATCH (e:Etudiant {id: $id})
            SET e.nom = $nom, e.filiere = $filiere
            """,
            id=eid, nom=doc.get("nom", eid), filiere=doc.get("filiere", ""),
        )
        if "metier_vise" in mises_a_jour:
            s.run("MATCH (:Etudiant {id: $id})-[r:VISE]->() DELETE r", id=eid)
            s.run(
                """
                MATCH (e:Etudiant {id: $id})
                MERGE (m:Metier {code: $m})
                MERGE (e)-[:VISE]->(m)
                """,
                id=eid, m=doc["metier_vise"],
            )
    driver.close()
    return True


def supprimer_etudiant(eid: str) -> bool:
    """Supprime un étudiant dans MongoDB et son nœud + relations dans Neo4j."""
    db = _get_mongo()
    res = db.etudiants.delete_one({"_id": eid})
    if res.deleted_count == 0:
        return False

    driver = _get_neo4j()
    with driver.session() as s:
        s.run("MATCH (e:Etudiant {id: $id}) DETACH DELETE e", id=eid)
    driver.close()
    return True


# ============================================================
# 3. TEST RAPIDE DU CYCLE CRUD COMPLET
# ============================================================

if __name__ == "__main__":
    code_test = "F-TEST-CRUD"
    # Nettoyage préventif si relancé
    supprimer_formation(code_test)

    print("1. CREATE :", creer_formation({
        "_id": code_test,
        "titre": "Formation Test CRUD",
        "description": "Test de création MongoDB + Neo4j",
        "duree_h": 10,
        "cout": 100,
        "niveau": 1,
        "domaine": "Data Science",
        "requiert": [],
        "enseigne": [{"competence": "C-PYTHON", "niveau": 1}],
    })["_id"])

    print("2. READ   :", lire_formation_par_id(code_test)["titre"])

    print("3. UPDATE :", modifier_formation(code_test, {"titre": "Formation Test CRUD (Modifiée)", "cout": 150}))
    print("   APRÈS  :", lire_formation_par_id(code_test)["titre"], "| coût:", lire_formation_par_id(code_test)["cout"])

    print("4. DELETE :", supprimer_formation(code_test))
    print("   APRÈS  :", lire_formation_par_id(code_test))
