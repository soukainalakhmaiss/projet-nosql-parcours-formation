from pymongo import MongoClient
from neo4j import GraphDatabase

MONGO_URI = "mongodb://localhost:27017"
NEO4J_URI = "bolt://localhost:7687"
NEO4J_AUTH = ("neo4j", "motdepasse123")


def sync_all():
    db = MongoClient(MONGO_URI)["parcours"]
    driver = GraphDatabase.driver(NEO4J_URI, auth=NEO4J_AUTH)

    with driver.session() as s:
        # Contrainte pour le 5e label : Domaine
        s.run("CREATE CONSTRAINT domaine_nom IF NOT EXISTS FOR (d:Domaine) REQUIRE d.nom IS UNIQUE")

        # 1. Compétences + Domaines
        for c in db.competences.find():
            s.run(
                """
                MERGE (c:Competence {code: $code})
                SET c.nom = $nom, c.description = $desc
                MERGE (d:Domaine {nom: $dom})
                MERGE (c)-[:APPARTIENT_A]->(d)
                """,
                code=c["_id"], nom=c["nom"], desc=c.get("description", ""), dom=c["domaine"]
            )
        print("Compétences & Domaines synchronisés.")

        # 2. Formations (ENSEIGNE, REQUIERT, APPARTIENT_A)
        for f in db.formations.find():
            code = f["_id"]
            s.run(
                """
                MERGE (f:Formation {code: $code})
                SET f.titre = $titre, f.duree_h = $duree, f.cout = $cout, f.niveau = $niveau
                MERGE (d:Domaine {nom: $dom})
                MERGE (f)-[:APPARTIENT_A]->(d)
                """,
                code=code,
                titre=f["titre"],
                duree=f["duree_h"],
                cout=f.get("cout", 0),
                niveau=f.get("niveau", 1),
                dom=f.get("domaine", "Data Science"),
            )
            s.run("MATCH (:Formation {code: $code})-[r:ENSEIGNE|REQUIERT]->() DELETE r", code=code)
            for r in f.get("requiert", []):
                s.run(
                    """
                    MATCH (f:Formation {code: $code})
                    MERGE (c:Competence {code: $c})
                    MERGE (f)-[x:REQUIERT]->(c) SET x.niveau_min = $n
                    """,
                    code=code, c=r["competence"], n=r["niveau_min"]
                )
            for e in f.get("enseigne", []):
                s.run(
                    """
                    MATCH (f:Formation {code: $code})
                    MERGE (c:Competence {code: $c})
                    MERGE (f)-[x:ENSEIGNE]->(c) SET x.niveau = $n
                    """,
                    code=code, c=e["competence"], n=e["niveau"]
                )
        print("Formations synchronisées.")

        # 3. Métiers (EXIGE)
        for m in db.metiers.find():
            code = m["_id"]
            s.run(
                """
                MERGE (m:Metier {code: $code})
                SET m.intitule = $intitule, m.secteur = $secteur
                """,
                code=code, intitule=m["intitule"], secteur=m.get("secteur", "")
            )
            s.run("MATCH (:Metier {code: $code})-[r:EXIGE]->() DELETE r", code=code)
            for x in m.get("competences_exigees", []):
                s.run(
                    """
                    MATCH (m:Metier {code: $code})
                    MERGE (c:Competence {code: $c})
                    MERGE (m)-[r:EXIGE]->(c)
                    SET r.niveau = $n, r.importance = $imp
                    """,
                    code=code, c=x["competence"], n=x["niveau"], imp=x["importance"]
                )
        print("Métiers synchronisés.")

        # 4. Étudiants (VISE, MAITRISE, A_SUIVI)
        for e in db.etudiants.find():
            eid = e["_id"]
            s.run(
                """
                MERGE (e:Etudiant {id: $id})
                SET e.nom = $nom, e.filiere = $filiere
                """,
                id=eid, nom=e.get("nom", eid), filiere=e.get("filiere", "")
            )
            s.run("MATCH (:Etudiant {id: $id})-[r:VISE|MAITRISE|A_SUIVI]->() DELETE r", id=eid)
            if e.get("metier_vise"):
                s.run(
                    """
                    MATCH (e:Etudiant {id: $id})
                    MERGE (m:Metier {code: $m})
                    MERGE (e)-[:VISE]->(m)
                    """,
                    id=eid, m=e["metier_vise"]
                )
            for c in e.get("competences", []):
                s.run(
                    """
                    MATCH (e:Etudiant {id: $id})
                    MERGE (comp:Competence {code: $c})
                    MERGE (e)-[r:MAITRISE]->(comp) SET r.niveau = $n
                    """,
                    id=eid, c=c["competence"], n=c["niveau"]
                )
            for fs in e.get("formations_suivies", []):
                s.run(
                    """
                    MATCH (e:Etudiant {id: $id})
                    MERGE (f:Formation {code: $f})
                    MERGE (e)-[r:A_SUIVI]->(f) SET r.date = $d
                    """,
                    id=eid, f=fs["formation"], d=fs.get("date", "")
                )
        print("Étudiants synchronisés.")

        # Décompte final de vérification EMSI
        nb_nodes = s.run("MATCH (n) RETURN count(n) AS total").single()["total"]
        nb_rels = s.run("MATCH ()-[r]->() RETURN count(r) AS total").single()["total"]
        print(f"TOTAL Neo4j : {nb_nodes} nœuds (objectif >= 500 : {'OK' if nb_nodes >= 500 else 'NON'})")
        print(f"TOTAL Neo4j : {nb_rels} relations (objectif >= 1500 : {'OK' if nb_rels >= 1500 else 'NON'})")

    driver.close()


if __name__ == "__main__":
    sync_all()
