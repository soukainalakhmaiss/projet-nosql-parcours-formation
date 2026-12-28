"""Synchronisation MongoDB -> Neo4j, rejouable sans doublons."""
from neo4j import GraphDatabase
from pymongo import MongoClient

AUTH = ("neo4j", "motdepasse123")  # mets ton mot de passe
db = MongoClient("mongodb://localhost:27017")["parcours"]

CONTRAINTES = [("Formation", "code"), ("Competence", "code"), ("Metier", "code"),
               ("Etudiant", "id"), ("Domaine", "nom")]

Q_COMP = """
UNWIND $docs AS d
MERGE (c:Competence {code: d._id}) SET c.nom = d.nom
MERGE (dom:Domaine {nom: d.domaine})
MERGE (c)-[:APPARTIENT_A]->(dom)
"""
Q_FORM = """
UNWIND $docs AS d
MERGE (f:Formation {code: d._id})
SET f.titre = d.titre, f.duree_h = d.duree_h, f.cout = d.cout, f.niveau = d.niveau
FOREACH (r IN d.requiert |
  MERGE (c:Competence {code: r.competence})
  MERGE (f)-[x:REQUIERT]->(c) SET x.niveau_min = r.niveau_min)
FOREACH (r IN d.enseigne |
  MERGE (c:Competence {code: r.competence})
  MERGE (f)-[x:ENSEIGNE]->(c) SET x.niveau = r.niveau)
FOREACH (nom IN CASE WHEN d.domaine IS NULL THEN [] ELSE [d.domaine] END |
  MERGE (dom:Domaine {nom: nom}) MERGE (f)-[:APPARTIENT_A]->(dom))
"""
Q_METIER = """
UNWIND $docs AS d
MERGE (m:Metier {code: d._id}) SET m.intitule = d.intitule, m.secteur = d.secteur
FOREACH (r IN d.competences_exigees |
  MERGE (c:Competence {code: r.competence})
  MERGE (m)-[x:EXIGE]->(c) SET x.niveau = r.niveau, x.importance = r.importance)
"""
Q_ETU = """
UNWIND $docs AS d
MERGE (e:Etudiant {id: d._id}) SET e.nom = d.nom, e.filiere = d.filiere
MERGE (m:Metier {code: d.metier_vise})
MERGE (e)-[:VISE]->(m)
FOREACH (r IN d.competences |
  MERGE (c:Competence {code: r.competence})
  MERGE (e)-[x:MAITRISE]->(c) SET x.niveau = r.niveau)
FOREACH (r IN coalesce(d.formations_suivies, []) |
  MERGE (f:Formation {code: r.formation})
  MERGE (e)-[x:A_SUIVI]->(f) SET x.date = r.date)
"""


def synchroniser(tx):
    # On efface les relations puis on les recrée : une valeur retirée de MongoDB disparaît aussi
    tx.run("MATCH (:Formation|Metier|Etudiant|Competence)-[r:ENSEIGNE|REQUIERT|EXIGE|VISE|MAITRISE|A_SUIVI|APPARTIENT_A]->() DELETE r")
    for requete, nom in [(Q_COMP, "competences"), (Q_FORM, "formations"),
                         (Q_METIER, "metiers"), (Q_ETU, "etudiants")]:
        docs = list(db[nom].find())
        if not docs:
            raise RuntimeError(f"Collection vide : {nom} (remplis MongoDB d'abord)")
        tx.run(requete, docs=docs)


with GraphDatabase.driver("bolt://localhost:7687", auth=AUTH) as driver:
    with driver.session() as s:
        for label, prop in CONTRAINTES:
            s.run(f"CREATE CONSTRAINT {label.lower()}_{prop} IF NOT EXISTS "
                  f"FOR (n:{label}) REQUIRE n.{prop} IS UNIQUE")
        s.execute_write(synchroniser)  # tout ou rien
        n = s.run("MATCH (n) RETURN count(n) AS t").single()["t"]
        r = s.run("MATCH ()-[r]->() RETURN count(r) AS t").single()["t"]
        print(f"{n} nœuds, {r} relations")
