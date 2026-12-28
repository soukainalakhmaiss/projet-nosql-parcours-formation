"""Dijkstra, Jaccard et PageRank en Python (aucun plugin Neo4j nécessaire)."""
import heapq
import sys
from collections import defaultdict

AUTH = ("neo4j", "motdepasse123")  # mets ton mot de passe


def dijkstra(formations, acquis, cible, niveau):
    """Chemin le moins long (en heures) vers une compétence.
    Limite : il suit UN prérequis à la fois ; les autres sont signalés."""
    aretes = defaultdict(list)
    for f in formations:
        sources = [(r["competence"], r["niveau_min"]) for r in f["requiert"]
                   if acquis.get(r["competence"], 0) < r["niveau_min"]] or ["DEPART"]
        for s in sources:
            for e in f["enseigne"]:
                for n in range(1, e["niveau"] + 1):
                    aretes[s].append(((e["competence"], n), f["duree_h"], f["code"], sources))
    file = [(0, 0, "DEPART", [], [])]
    vus, i = set(), 0
    while file:
        cout, _, noeud, chemin, autres = heapq.heappop(file)
        if noeud == (cible, niveau):
            suivies = {code for code, _ in chemin}
            return {"heures": cout, "formations": [c for c, _ in chemin],
                    "autres_prerequis": autres} if suivies else None
        if noeud in vus:
            continue
        vus.add(noeud)
        for suivant, duree, code, sources in aretes[noeud]:
            i += 1
            manquants = [s for s in sources if s not in ("DEPART", noeud)]
            heapq.heappush(file, (cout + duree, i, suivant, chemin + [(code, suivant)],
                                  autres + manquants))
    return None


def jaccard(a, b):
    return len(a & b) / len(a | b) if a | b else 0.0


def pagerank(aretes, d=0.85, tours=50):
    """aretes : liste de (prérequis, compétence). Le score va vers le PRÉREQUIS."""
    noeuds = {n for a in aretes for n in a}
    if not noeuds:
        return {}
    voisins = defaultdict(list)
    for pre, comp in aretes:
        voisins[comp].append(pre)
    score = {n: 1 / len(noeuds) for n in noeuds}
    for _ in range(tours):
        perdu = sum(score[n] for n in noeuds if not voisins[n])
        nouveau = {n: (1 - d + d * perdu) / len(noeuds) for n in noeuds}
        for n, v in voisins.items():
            for p in v:
                nouveau[p] += d * score[n] / len(v)
        score = nouveau
    return score


def lire_neo4j(eid):
    from neo4j import GraphDatabase
    with GraphDatabase.driver("bolt://localhost:7687", auth=AUTH) as driver:
        def q(texte, **p):
            return driver.execute_query(texte, **p).records
        formations = [r.data() for r in q("""
            MATCH (f:Formation) WHERE f.duree_h IS NOT NULL
            RETURN f.code AS code, f.duree_h AS duree_h,
              [(f)-[x:REQUIERT]->(c) | {competence:c.code, niveau_min:x.niveau_min}] AS requiert,
              [(f)-[x:ENSEIGNE]->(c) | {competence:c.code, niveau:x.niveau}] AS enseigne""")]
        acquis = {r["c"]: r["n"] for r in q(
            "MATCH (:Etudiant {id:$id})-[x:MAITRISE]->(c) RETURN c.code AS c, x.niveau AS n", id=eid)}
        lacunes = [r.data() for r in q("""
            MATCH (e:Etudiant {id:$id})-[:VISE]->()-[x:EXIGE]->(c)
            OPTIONAL MATCH (e)-[k:MAITRISE]->(c)
            WITH c, x, coalesce(k.niveau,0) AS a WHERE a < x.niveau
            RETURN c.code AS code, x.niveau AS niveau""", id=eid)]
        etudiants = {r["id"]: set(r["comps"]) for r in q(
            "MATCH (e:Etudiant)-[:MAITRISE]->(c) RETURN e.id AS id, collect(c.code) AS comps")}
    return formations, acquis, lacunes, etudiants


if __name__ == "__main__":
    eid = sys.argv[1] if len(sys.argv) > 1 else "E-001"
    formations, acquis, lacunes, etudiants = lire_neo4j(eid)
    print("--- Dijkstra")
    for l in lacunes:
        print(l["code"], dijkstra(formations, acquis, l["code"], l["niveau"]) or "bloquée")
    print("--- Jaccard")
    moi = etudiants.get(eid, set())
    proches = sorted(((jaccard(moi, c), i) for i, c in etudiants.items() if i != eid), reverse=True)
    print(proches[:5])
    print("--- PageRank")
    aretes = [(r["competence"], e["competence"]) for f in formations
              for r in f["requiert"] for e in f["enseigne"]]
    print(sorted(pagerank(aretes).items(), key=lambda x: -x[1])[:10])
