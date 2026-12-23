import json
import random
from pathlib import Path
from pymongo import MongoClient

random.seed(42)
DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)

DOMAINES = [
    "Data Science",
    "Développement",
    "Cloud & DevOps",
    "BI & Analytics",
    "Bases de Données",
    "IA Avancée",
]

BASE_COMPETENCES = [
    ("C-PYTHON", "Python", "Data Science"),
    ("C-SQL", "SQL", "Bases de Données"),
    ("C-STATS", "Statistiques", "Data Science"),
    ("C-ML", "Machine Learning", "IA Avancée"),
    ("C-DATAVIZ", "Data Visualisation", "BI & Analytics"),
    ("C-DL", "Deep Learning", "IA Avancée"),
    ("C-NLP", "NLP", "IA Avancée"),
    ("C-BIGDATA", "Big Data", "Data Science"),
    ("C-CLOUD", "Cloud", "Cloud & DevOps"),
    ("C-DOCKER", "Docker", "Cloud & DevOps"),
    ("C-GIT", "Git", "Développement"),
    ("C-LINUX", "Linux", "Cloud & DevOps"),
    ("C-API", "API REST", "Développement"),
    ("C-REACT", "React", "Développement"),
    ("C-NOSQL", "NoSQL", "Bases de Données"),
    ("C-EXCEL", "Excel", "BI & Analytics"),
    ("C-POWERBI", "Power BI", "BI & Analytics"),
    ("C-MATH", "Mathématiques", "Data Science"),
    ("C-ETL", "ETL", "Bases de Données"),
    ("C-MLOPS", "MLOps", "Cloud & DevOps"),
]

# 1. Compétences (60 au total)
competences = []
for cid, nom, dom in BASE_COMPETENCES:
    competences.append({
        "_id": cid,
        "nom": nom,
        "domaine": dom,
        "description": f"Maîtrise pratique de {nom} dans le domaine {dom}.",
        "mots_cles": [nom.lower(), dom.lower()],
    })

for i in range(21, 61):
    dom = DOMAINES[i % len(DOMAINES)]
    competences.append({
        "_id": f"C-EXT{i:02d}",
        "nom": f"Compétence {dom} {i}",
        "domaine": dom,
        "description": f"Compétence spécialisée #{i} rattachée au domaine {dom}.",
        "mots_cles": [dom.lower(), f"skill-{i}"],
    })

comp_ids = [c["_id"] for c in competences]
comp_dom = {c["_id"]: c["domaine"] for c in competences}

# 2. Formations (25 de base + 225 générées = 250)
base_formations_path = DATA_DIR / "formations.json"
formations = []
if base_formations_path.exists():
    with open(base_formations_path, "r", encoding="utf-8") as f:
        formations = json.load(f)

existing_ids = {f["_id"] for f in formations}
for f in formations:
    if "domaine" not in f:
        first_c = f["enseigne"][0]["competence"] if f.get("enseigne") else "C-PYTHON"
        f["domaine"] = comp_dom.get(first_c, "Data Science")

idx = 1
while len(formations) < 250:
    fid = f"F-GEN{idx:03d}"
    idx += 1
    if fid in existing_ids:
        continue
    niveau = random.choice([1, 2, 3])
    c_ens = random.choice(comp_ids)
    dom = comp_dom[c_ens]
    req_list = []
    if niveau > 1:
        possible_reqs = [c for c in comp_ids if c != c_ens]
        req_count = random.randint(1, 2)
        for rc in random.sample(possible_reqs, req_count):
            req_list.append({"competence": rc, "niveau_min": random.randint(1, niveau - 1)})
    formations.append({
        "_id": fid,
        "titre": f"Module {dom} #{idx} (Niveau {niveau})",
        "description": f"Formation pratique de niveau {niveau} en {dom}.",
        "duree_h": random.choice([12, 16, 20, 24, 30, 36]),
        "cout": random.choice([120, 150, 180, 220, 280, 350]),
        "niveau": niveau,
        "domaine": dom,
        "requiert": req_list,
        "enseigne": [{"competence": c_ens, "niveau": niveau}],
    })

form_ids = [f["_id"] for f in formations]

# 3. Métiers (40 au total)
metiers_base = [
    ("M-DA", "Data Analyst", "BI & Analytics", [("C-SQL", 2, 5), ("C-EXCEL", 2, 4), ("C-POWERBI", 2, 4), ("C-DATAVIZ", 2, 5), ("C-STATS", 2, 3)]),
    ("M-DS", "Data Scientist", "Data Science", [("C-PYTHON", 3, 5), ("C-STATS", 2, 5), ("C-ML", 3, 5), ("C-DL", 2, 4), ("C-SQL", 2, 3)]),
    ("M-DE", "Data Engineer", "Bases de Données", [("C-PYTHON", 2, 4), ("C-SQL", 3, 5), ("C-ETL", 2, 5), ("C-BIGDATA", 2, 4), ("C-DOCKER", 2, 3)]),
    ("M-MLE", "MLOps Engineer", "Cloud & DevOps", [("C-ML", 2, 4), ("C-DOCKER", 2, 5), ("C-CLOUD", 2, 5), ("C-MLOPS", 2, 5), ("C-LINUX", 2, 3)]),
]

metiers = []
for mid, intitule, secteur, exiges in metiers_base:
    metiers.append({
        "_id": mid,
        "intitule": intitule,
        "secteur": secteur,
        "description": f"Profil métier {intitule} ({secteur}).",
        "competences_exigees": [
            {"competence": c, "niveau": n, "importance": imp} for c, n, imp in exiges
        ],
    })

for i in range(5, 41):
    secteur = DOMAINES[i % len(DOMAINES)]
    chosen = random.sample(comp_ids, random.randint(4, 6))
    metiers.append({
        "_id": f"M-GEN{i:02d}",
        "intitule": f"Spécialiste {secteur} #{i}",
        "secteur": secteur,
        "description": f"Métier spécialisé dans le secteur {secteur}.",
        "competences_exigees": [
            {"competence": c, "niveau": random.randint(2, 3), "importance": random.randint(2, 5)}
            for c in chosen
        ],
    })

metier_ids = [m["_id"] for m in metiers]

# 4. Étudiants (700 au total -> total global = 60 + 250 + 40 + 700 = 1 050 documents)
filieres = ["IA & Data", "Génie Logiciel", "Cloud & Cybersécurité", "BI & Décisionnel"]
etudiants = []
for i in range(1, 701):
    eid = f"E-{i:03d}"
    chosen_comp = random.sample(comp_ids, random.randint(2, 5))
    chosen_form = random.sample(form_ids, random.randint(1, 3))
    etudiants.append({
        "_id": eid,
        "nom": f"Etudiant {i}",
        "filiere": random.choice(filieres),
        "metier_vise": random.choice(metier_ids),
        "competences": [
            {"competence": c, "niveau": random.randint(1, 2)} for c in chosen_comp
        ],
        "formations_suivies": [
            {"formation": fid, "date": f"2026-{random.randint(1,12):02d}-15"} for fid in chosen_form
        ],
    })

# Sauvegarde JSON
for name, data in [
    ("competences.json", competences),
    ("formations.json", formations),
    ("metiers.json", metiers),
    ("etudiants.json", etudiants),
]:
    with open(DATA_DIR / name, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

# Insertion / mise à jour MongoDB
db = MongoClient("mongodb://localhost:27017")["parcours"]
for col_name, docs in [
    ("competences", competences),
    ("formations", formations),
    ("metiers", metiers),
    ("etudiants", etudiants),
]:
    db[col_name].delete_many({})
    db[col_name].insert_many(docs)
    print(f"'{col_name}' : {len(docs)} documents insérés.")

total = sum(db[c].count_documents({}) for c in ["competences", "formations", "metiers", "etudiants"])
print(f"TOTAL MongoDB : {total} documents (objectif >= 1000 : {'OK' if total >= 1000 else 'NON'})")
