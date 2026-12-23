import time
import sys
from pathlib import Path
from neo4j import GraphDatabase

sys.path.append(str(Path(__file__).resolve().parent.parent))
from src.moteur import recommander_parcours, comparer_algorithmes, NEO4J_URI, NEO4J_AUTH
from src.sync import sync_all


def test_respect_prerequis():
    """Aucune formation ne doit apparaître avant que ses prérequis soient acquis."""
    driver = GraphDatabase.driver(NEO4J_URI, auth=NEO4J_AUTH)
    with driver.session() as s:
        acquis = {
            r["c"]: r["n"]
            for r in s.run(
                "MATCH (:Etudiant {id: 'E-001'})-[k:MAITRISE]->(c:Competence) "
                "RETURN c.code AS c, k.niveau AS n"
            )
        }
    driver.close()

    res = recommander_parcours("E-001", strategie="glouton_ratio")
    for f in res["parcours"]:
        for comp_req, niv_min in f["requiert"]:
            assert acquis.get(comp_req, 0) >= niv_min, (
                f"Prérequis non respecté pour {f['code']}: {comp_req} requis={niv_min}, acquis={acquis.get(comp_req, 0)}"
            )
        for comp_ens, niv_att in f["enseigne"]:
            if niv_att > acquis.get(comp_ens, 0):
                acquis[comp_ens] = niv_att
    print("OK : test_respect_prerequis")


def test_performance_moins_de_2s():
    """La recommandation doit s'exécuter en moins de 2 secondes."""
    start = time.time()
    recommander_parcours("E-001", strategie="glouton_ratio")
    elapsed = time.time() - start
    assert elapsed < 2.0, f"Trop lent : {elapsed:.2f}s"
    print(f"OK : test_performance_moins_de_2s ({elapsed:.3f}s)")


def test_comparaison_deux_algorithmes():
    """Les deux algorithmes retournent une structure valide."""
    res = comparer_algorithmes("E-001")
    assert "glouton_ratio" in res and "cout_minimal" in res
    assert res["glouton_ratio"]["duree_totale_h"] >= 0
    assert res["cout_minimal"]["cout_total"] >= 0
    print("OK : test_comparaison_deux_algorithmes")


def test_sync_idempotente():
    """Deux synchronisations successives ne créent aucun doublon."""
    driver = GraphDatabase.driver(NEO4J_URI, auth=NEO4J_AUTH)
    with driver.session() as s:
        n1 = s.run("MATCH (n) RETURN count(n) AS c").single()["c"]
        r1 = s.run("MATCH ()-[r]->() RETURN count(r) AS c").single()["c"]

    sync_all()

    with driver.session() as s:
        n2 = s.run("MATCH (n) RETURN count(n) AS c").single()["c"]
        r2 = s.run("MATCH ()-[r]->() RETURN count(r) AS c").single()["c"]
    driver.close()

    assert n1 == n2 and r1 == r2, f"Doublons détectés : ({n1},{r1}) -> ({n2},{r2})"
    print(f"OK : test_sync_idempotente ({n2} nœuds, {r2} relations)")


if __name__ == "__main__":
    test_respect_prerequis()
    test_performance_moins_de_2s()
    test_comparaison_deux_algorithmes()
    test_sync_idempotente()
    print("\nTous les tests de Soukaina sont PASSÉS avec succès !")
