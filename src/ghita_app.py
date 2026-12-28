import streamlit as st

from ghita_algos import dijkstra, lire_neo4j
from moteur import recommander_parcours  # moteur de Soukaina


def nettoyer(parcours, formations, acquis, lacunes):
    """Retire les formations inutiles du parcours."""
    infos = {f["code"]: f for f in formations}

    def valide(liste):
        niveaux = dict(acquis)
        for f in liste:
            fiche = infos[f["code"]]
            # les prérequis doivent être acquis avant la formation
            if any(niveaux.get(r["competence"], 0) < r["niveau_min"] for r in fiche["requiert"]):
                return False
            for e in fiche["enseigne"]:
                c = e["competence"]
                niveaux[c] = max(niveaux.get(c, 0), e["niveau"])
        # toutes les lacunes doivent être comblées à la fin
        return all(niveaux.get(l["code"], 0) >= l["niveau"] for l in lacunes)

    for f in list(parcours):
        essai = [x for x in parcours if x is not f]
        if valide(essai):
            parcours = essai
    return parcours


st.title("Lacunes et parcours")
eid = st.text_input("Identifiant étudiant", "E-085")
page = st.sidebar.radio("Page", ["Lacunes", "Parcours", "Chemins"])
formations, acquis, lacunes, _ = lire_neo4j(eid)

if page == "Lacunes":
    st.table([{"compétence": l["code"], "actuel": acquis.get(l["code"], 0),
               "requis": l["niveau"]} for l in lacunes])
elif page == "Parcours":
    res = recommander_parcours(eid)
    atteignables = [l for l in lacunes if l["code"] not in str(res["bloquees"])]
    parcours = nettoyer(res["parcours"], formations, acquis, atteignables)
    st.table([{"ordre": i, "code": f["code"], "titre": f["titre"], "heures": f["duree_h"]}
              for i, f in enumerate(parcours, 1)])
    st.write(f"Total : {sum(f['duree_h'] for f in parcours)} heures")
    if res["bloquees"]:
        st.warning(f"Compétences bloquées : {res['bloquees']}")
else:
    for l in lacunes:
        r = dijkstra(formations, acquis, l["code"], l["niveau"])
        if not r:
            st.write(f"{l['code']} : aucune formation trouvée")
            continue
        noms = [eid] + r["formations"] + [l["code"]]
        liens = "".join(f'"{a}" -> "{b}";' for a, b in zip(noms, noms[1:]))
        st.subheader(f"{l['code']} ({r['heures']} h)")
        st.graphviz_chart(f"digraph {{rankdir=LR; {liens}}}")
        if r["autres_prerequis"]:
            st.caption(f"Autres prérequis à vérifier : {r['autres_prerequis']}")