from neo4j import GraphDatabase

NEO4J_URI = "bolt://localhost:7687"
NEO4J_AUTH = ("neo4j", "motdepasse123")


def get_lacunes(session, etudiant_id: str) -> list[dict]:
    """Calcule les lacunes de l'étudiant pour son métier visé."""
    query = """
    MATCH (e:Etudiant {id: $id})-[:VISE]->(:Metier)-[x:EXIGE]->(c:Competence)
    OPTIONAL MATCH (e)-[k:MAITRISE]->(c)
    WITH c, x, coalesce(k.niveau, 0) AS actuel
    WHERE actuel < x.niveau
    RETURN c.code AS code, actuel, x.niveau AS requis, coalesce(x.importance, 1) AS importance
    ORDER BY importance DESC
    """
    return [record.data() for record in session.run(query, id=etudiant_id)]


def get_catalogue_graphe(session) -> dict:
    """Charge la structure formations/prérequis/compétences/coût depuis Neo4j."""
    formations = {}
    for rec in session.run(
        "MATCH (f:Formation) RETURN f.code AS code, f.titre AS titre, "
        "f.duree_h AS duree_h, coalesce(f.cout, 0) AS cout"
    ):
        formations[rec["code"]] = {
            "code": rec["code"],
            "titre": rec["titre"],
            "duree_h": rec["duree_h"] or 1,
            "cout": rec["cout"] or 0,
            "requiert": [],
            "enseigne": []
        }

    for rec in session.run(
        "MATCH (f:Formation)-[r:REQUIERT]->(c:Competence) "
        "RETURN f.code AS f, c.code AS c, r.niveau_min AS n"
    ):
        if rec["f"] in formations:
            formations[rec["f"]]["requiert"].append((rec["c"], rec["n"]))

    for rec in session.run(
        "MATCH (f:Formation)-[r:ENSEIGNE]->(c:Competence) "
        "RETURN f.code AS f, c.code AS c, r.niveau AS n"
    ):
        if rec["f"] in formations:
            formations[rec["f"]]["enseigne"].append((rec["c"], rec["n"]))

    return formations


def recommander_parcours(etudiant_id: str, strategie: str = "glouton_ratio") -> dict:
    """
    Génère un parcours ordonné respectant les prérequis.
    strategie :
      - 'glouton_ratio' : maximise (importance gagnée / durée_h)
      - 'cout_minimal'  : minimise le coût (cout / importance gagnée)
    """
    driver = GraphDatabase.driver(NEO4J_URI, auth=NEO4J_AUTH)
    with driver.session() as session:
        acquis = {
            r["code"]: r["niveau"]
            for r in session.run(
                "MATCH (e:Etudiant {id: $id})-[k:MAITRISE]->(c:Competence) "
                "RETURN c.code AS code, k.niveau AS niveau",
                id=etudiant_id
            )
        }
        suivies = {
            r["code"]
            for r in session.run(
                "MATCH (e:Etudiant {id: $id})-[:A_SUIVI]->(f:Formation) "
                "RETURN f.code AS code",
                id=etudiant_id
            )
        }
        lacunes_init = get_lacunes(session, etudiant_id)
        if not lacunes_init:
            driver.close()
            return {"strategie": strategie, "parcours": [], "bloquees": [], "duree_totale_h": 0, "cout_total": 0}

        formations = get_catalogue_graphe(session)
    driver.close()

    cibles = {l["code"]: (l["requis"], l["importance"]) for l in lacunes_init}
    parcours = []
    duree_totale = 0
    cout_total = 0
    visitees = set(suivies)

    while True:
        restantes = {
            c: (niv_req, imp)
            for c, (niv_req, imp) in cibles.items()
            if acquis.get(c, 0) < niv_req
        }
        if not restantes:
            break

        # Identification des compétences utiles (lacunes + prérequis manquants, sans boucle infinie)
        a_explorer = list(restantes.keys())
        vues_comp = set(restantes.keys())
        while a_explorer:
            comp = a_explorer.pop()
            for f in formations.values():
                if f["code"] in visitees:
                    continue
                if any(c == comp for c, _ in f["enseigne"]):
                    for req_c, req_n in f["requiert"]:
                        if acquis.get(req_c, 0) < req_n and req_c not in vues_comp:
                            vues_comp.add(req_c)
                            a_explorer.append(req_c)

        # Filtrage des formations accessibles et utiles
        candidates = []
        for f in formations.values():
            if f["code"] in visitees:
                continue
            if not all(acquis.get(c, 0) >= n_min for c, n_min in f["requiert"]):
                continue
            gain = 0.0
            for c, n_att in f["enseigne"]:
                if c in vues_comp and n_att > acquis.get(c, 0):
                    imp = restantes[c][1] if c in restantes else 1.0
                    gain += imp
            if gain > 0:
                if strategie == "cout_minimal":
                    # On veut le score le plus bas (coût minimal par unité de gain)
                    score = (f["cout"] / gain)
                else:
                    # glouton_ratio : on veut le score le plus haut
                    score = (gain / f["duree_h"])
                candidates.append((score, f))

        if not candidates:
            break

        candidates.sort(key=lambda x: x[0], reverse=(strategie != "cout_minimal"))
        _, choisie = candidates[0]

        parcours.append({
            "code": choisie["code"],
            "titre": choisie["titre"],
            "duree_h": choisie["duree_h"],
            "cout": choisie["cout"],
            "enseigne": choisie["enseigne"],
            "requiert": choisie["requiert"],
        })
        duree_totale += choisie["duree_h"]
        cout_total += choisie["cout"]
        visitees.add(choisie["code"])

        for c, n_att in choisie["enseigne"]:
            if n_att > acquis.get(c, 0):
                acquis[c] = n_att

    bloquees = [
        {"code": c, "requis": niv_req, "acquis": acquis.get(c, 0)}
        for c, (niv_req, _) in cibles.items()
        if acquis.get(c, 0) < niv_req
    ]

    return {
        "strategie": strategie,
        "parcours": parcours,
        "bloquees": bloquees,
        "duree_totale_h": duree_totale,
        "cout_total": cout_total,
    }


def comparer_algorithmes(etudiant_id: str) -> dict:
    """Compare les deux stratégies de recommandation sur le même étudiant."""
    r1 = recommander_parcours(etudiant_id, strategie="glouton_ratio")
    r2 = recommander_parcours(etudiant_id, strategie="cout_minimal")
    return {"glouton_ratio": r1, "cout_minimal": r2}


if __name__ == "__main__":
    eid = "E-001"
    res = comparer_algorithmes(eid)
    for nom, data in res.items():
        print(f"\n=== Stratégie : {nom} (étudiant {eid}) ===")
        print(f"Formations : {len(data['parcours'])} | Durée : {data['duree_totale_h']}h | Coût : {data['cout_total']}€")
        for f in data["parcours"]:
            print(f"  - {f['code']} : {f['titre']} ({f['duree_h']}h, {f['cout']}€)")
        if data["bloquees"]:
            print(f"  Compétences bloquées : {data['bloquees']}")
