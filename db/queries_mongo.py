from pymongo import MongoClient, ASCENDING

db = MongoClient("mongodb://localhost:27017")["parcours"]


def run_queries():
    print("=== Q1 : Formations de niveau 1 et coût <= 150€ ===")
    q1 = list(db.formations.find(
        {"niveau": 1, "cout": {"$lte": 150}},
        {"_id": 1, "titre": 1, "duree_h": 1, "cout": 1}
    ).limit(5))
    for doc in q1:
        print(doc)

    print("\n=== Q2 : Étudiants de la filière 'IA & Data' visant 'M-DS' ===")
    q2 = list(db.etudiants.find(
        {"filiere": "IA & Data", "metier_vise": "M-DS"},
        {"_id": 1, "nom": 1, "competences": 1}
    ).limit(5))
    for doc in q2:
        print(doc)

    print("\n=== Q3 : Formations nécessitant Python (C-PYTHON) en prérequis ===")
    q3 = list(db.formations.find(
        {"requiert.competence": "C-PYTHON"},
        {"_id": 1, "titre": 1, "niveau": 1}
    ).limit(5))
    for doc in q3:
        print(doc)

    print("\n=== Q4 : Métiers exigeant au moins une compétence d'importance 5 ===")
    q4 = list(db.metiers.find(
        {"competences_exigees.importance": 5},
        {"_id": 1, "intitule": 1, "secteur": 1}
    ).limit(5))
    for doc in q4:
        print(doc)

    print("\n=== Q5 : Compétences du domaine 'IA Avancée' ===")
    q5 = list(db.competences.find(
        {"domaine": "IA Avancée"},
        {"_id": 1, "nom": 1}
    ).limit(5))
    for doc in q5:
        print(doc)

    print("\n=== Q6 (Pipeline $group) : Statistiques des formations par niveau ===")
    q6 = list(db.formations.aggregate([
        {
            "$group": {
                "_id": "$niveau",
                "nb_formations": {"$sum": 1},
                "duree_moy_h": {"$avg": "$duree_h"},
                "cout_moy": {"$avg": "$cout"},
                "cout_min": {"$min": "$cout"},
                "cout_max": {"$max": "$cout"},
            }
        },
        {"$sort": {"_id": 1}},
    ]))
    for doc in q6:
        print(doc)

    print("\n=== Q7 (Pipeline $unwind + $lookup) : Top 5 compétences les plus enseignées avec leur domaine ===")
    q7 = list(db.formations.aggregate([
        {"$unwind": "$enseigne"},
        {
            "$group": {
                "_id": "$enseigne.competence",
                "nb_formations": {"$sum": 1},
            }
        },
        {"$sort": {"nb_formations": -1}},
        {"$limit": 5},
        {
            "$lookup": {
                "from": "competences",
                "localField": "_id",
                "foreignField": "_id",
                "as": "details",
            }
        },
        {"$unwind": "$details"},
        {
            "$project": {
                "_id": 0,
                "code": "$_id",
                "nom": "$details.nom",
                "domaine": "$details.domaine",
                "nb_formations": 1,
            }
        },
    ]))
    for doc in q7:
        print(doc)

    print("\n=== Q8 (Pipeline $facet) : Tableau de bord synthétique du catalogue ===")
    q8 = list(db.formations.aggregate([
        {
            "$facet": {
                "par_domaine": [
                    {"$group": {"_id": "$domaine", "total": {"$sum": 1}}},
                    {"$sort": {"total": -1}},
                ],
                "tranches_cout": [
                    {
                        "$bucket": {
                            "groupBy": "$cout",
                            "boundaries": [0, 150, 250, 400],
                            "default": "400+",
                            "output": {"count": {"$sum": 1}},
                        }
                    }
                ],
                "resume_global": [
                    {
                        "$group": {
                            "_id": None,
                            "total_formations": {"$sum": 1},
                            "duree_totale_h": {"$sum": "$duree_h"},
                            "cout_moyen": {"$avg": "$cout"},
                        }
                    }
                ],
            }
        }
    ]))
    print(q8[0])


def benchmark_explain():
    print("\n\n=== BENCHMARK explain('executionStats') AVANT / APRÈS INDEX ===")
    query_filter = {"filiere": "IA & Data", "metier_vise": "M-DS"}

    # 1. Supprimer l'index s'il existe pour mesurer SANS index
    if "idx_filiere_metier" in db.etudiants.index_information():
        db.etudiants.drop_index("idx_filiere_metier")

    exp_before = db.etudiants.find(query_filter).explain()["executionStats"]
    print(f"AVANT index : docs examinés = {exp_before['totalDocsExamined']} | "
          f"clés examinées = {exp_before['totalKeysExamined']} | "
          f"retournés = {exp_before['nReturned']} | "
          f"temps = {exp_before['executionTimeMillis']} ms")

    # 2. Recréer l'index composé et mesurer AVEC index
    db.etudiants.create_index([("filiere", ASCENDING), ("metier_vise", ASCENDING)], name="idx_filiere_metier")

    exp_after = db.etudiants.find(query_filter).explain()["executionStats"]
    print(f"APRÈS index : docs examinés = {exp_after['totalDocsExamined']} | "
          f"clés examinées = {exp_after['totalKeysExamined']} | "
          f"retournés = {exp_after['nReturned']} | "
          f"temps = {exp_after['executionTimeMillis']} ms")


if __name__ == "__main__":
    run_queries()
    benchmark_explain()
