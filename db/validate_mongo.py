from pymongo import MongoClient, ASCENDING

db = MongoClient("mongodb://localhost:27017")["parcours"]

validators = {
    "competences": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["_id", "nom", "domaine", "description"],
            "properties": {
                "_id": {"bsonType": "string"},
                "nom": {"bsonType": "string"},
                "domaine": {"bsonType": "string"},
                "description": {"bsonType": "string"},
                "mots_cles": {"bsonType": "array", "items": {"bsonType": "string"}}
            }
        }
    },
    "formations": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["_id", "titre", "description", "duree_h", "cout", "niveau", "requiert", "enseigne"],
            "properties": {
                "_id": {"bsonType": "string"},
                "titre": {"bsonType": "string"},
                "description": {"bsonType": "string"},
                "duree_h": {"bsonType": "int", "minimum": 1},
                "cout": {"bsonType": ["int", "double"], "minimum": 0},
                "niveau": {"bsonType": "int", "minimum": 1, "maximum": 3},
                "domaine": {"bsonType": "string"},
                "requiert": {
                    "bsonType": "array",
                    "items": {
                        "bsonType": "object",
                        "required": ["competence", "niveau_min"],
                        "properties": {
                            "competence": {"bsonType": "string"},
                            "niveau_min": {"bsonType": "int", "minimum": 1, "maximum": 3}
                        }
                    }
                },
                "enseigne": {
                    "bsonType": "array",
                    "items": {
                        "bsonType": "object",
                        "required": ["competence", "niveau"],
                        "properties": {
                            "competence": {"bsonType": "string"},
                            "niveau": {"bsonType": "int", "minimum": 1, "maximum": 3}
                        }
                    }
                }
            }
        }
    },
    "metiers": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["_id", "intitule", "secteur", "competences_exigees"],
            "properties": {
                "_id": {"bsonType": "string"},
                "intitule": {"bsonType": "string"},
                "secteur": {"bsonType": "string"},
                "description": {"bsonType": "string"},
                "competences_exigees": {
                    "bsonType": "array",
                    "items": {
                        "bsonType": "object",
                        "required": ["competence", "niveau", "importance"],
                        "properties": {
                            "competence": {"bsonType": "string"},
                            "niveau": {"bsonType": "int", "minimum": 1, "maximum": 3},
                            "importance": {"bsonType": "int", "minimum": 1, "maximum": 5}
                        }
                    }
                }
            }
        }
    },
    "etudiants": {
        "$jsonSchema": {
            "bsonType": "object",
            "required": ["_id", "nom", "filiere", "metier_vise", "competences"],
            "properties": {
                "_id": {"bsonType": "string"},
                "nom": {"bsonType": "string"},
                "filiere": {"bsonType": "string"},
                "metier_vise": {"bsonType": "string"},
                "competences": {
                    "bsonType": "array",
                    "items": {
                        "bsonType": "object",
                        "required": ["competence", "niveau"],
                        "properties": {
                            "competence": {"bsonType": "string"},
                            "niveau": {"bsonType": "int", "minimum": 1, "maximum": 3}
                        }
                    }
                },
                "formations_suivies": {
                    "bsonType": "array",
                    "items": {
                        "bsonType": "object",
                        "required": ["formation", "date"],
                        "properties": {
                            "formation": {"bsonType": "string"},
                            "date": {"bsonType": "string"}
                        }
                    }
                }
            }
        }
    }
}

for col_name, schema in validators.items():
    if col_name in db.list_collection_names():
        db.command("collMod", col_name, validator=schema, validationLevel="strict")
    else:
        db.create_collection(col_name, validator=schema)
    print(f"Validation '$jsonSchema' appliquée sur '{col_name}'.")

# Index composés utiles pour les requêtes et le benchmark explain()
db.formations.create_index([("niveau", ASCENDING), ("cout", ASCENDING)], name="idx_niveau_cout")
db.formations.create_index([("domaine", ASCENDING), ("duree_h", ASCENDING)], name="idx_domaine_duree")
db.etudiants.create_index([("filiere", ASCENDING), ("metier_vise", ASCENDING)], name="idx_filiere_metier")
db.competences.create_index([("domaine", ASCENDING)], name="idx_comp_domaine")
print("Index composés MongoDB créés avec succès.")
