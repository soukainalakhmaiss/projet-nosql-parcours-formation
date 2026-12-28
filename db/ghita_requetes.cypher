// Avant de commencer : choisir un étudiant (le résultat de Q0 donne des identifiants)
// Q0
MATCH (e:Etudiant)-[:VISE]->(:Metier {code:'M-DA'}) RETURN e.id LIMIT 5;

:param id => 'E-XXX';

// Q1 - Lacunes (OPTIONAL MATCH)
MATCH (e:Etudiant {id:$id})-[:VISE]->(:Metier)-[x:EXIGE]->(c:Competence)
OPTIONAL MATCH (e)-[k:MAITRISE]->(c)
WITH c, x, coalesce(k.niveau,0) AS actuel
WHERE actuel < x.niveau
RETURN c.code AS competence, actuel, x.niveau AS requis, x.importance AS importance
ORDER BY importance DESC;

// Q2 - Formations accessibles tout de suite
MATCH (e:Etudiant {id:$id}), (f:Formation)
WHERE NOT (e)-[:A_SUIVI]->(f)
  AND NOT EXISTS {
    MATCH (f)-[p:REQUIERT]->(c:Competence)
    WHERE NOT EXISTS { MATCH (e)-[k:MAITRISE]->(c) WHERE k.niveau >= p.niveau_min }
  }
RETURN f.code, f.titre LIMIT 25;

// Q3 - Formations qui font progresser sur une lacune (COLLECT)
MATCH (e:Etudiant {id:$id})-[:VISE]->(:Metier)-[x:EXIGE]->(c)<-[g:ENSEIGNE]-(f:Formation)
OPTIONAL MATCH (e)-[k:MAITRISE]->(c)
WITH f, c, g, x, coalesce(k.niveau,0) AS actuel
WHERE actuel < x.niveau AND g.niveau > actuel
RETURN f.code, f.titre, collect(c.code) AS lacunes_visees, sum(x.importance) AS gain
ORDER BY gain DESC LIMIT 10;

// Q4 - Explication : pourquoi cette formation ?
MATCH (e:Etudiant {id:$id})-[:VISE]->(m:Metier)-[x:EXIGE]->(c)<-[g:ENSEIGNE]-(f:Formation)
OPTIONAL MATCH (e)-[k:MAITRISE]->(c)
WITH m, c, f, g, x, coalesce(k.niveau,0) AS actuel
WHERE actuel < x.niveau AND g.niveau > actuel
OPTIONAL MATCH (f)-[:REQUIERT]->(p:Competence)
RETURN f.titre AS formation, c.code AS enseigne, m.intitule AS metier, collect(p.code) AS prerequis
LIMIT 10;

// Q5 - Chaînes de prérequis (chemin de longueur variable)
MATCH path = (cible:Competence {code:'C-ML'})
  ((a)<-[:ENSEIGNE]-(f:Formation)-[:REQUIERT]->(b)){1,3} (pre:Competence)
RETURN [n IN nodes(path) | coalesce(n.titre, n.code)] AS chaine
LIMIT 10;

// Q6 - Compétences orphelines : exigées mais enseignées par aucune formation
MATCH (m:Metier)-[:EXIGE]->(c:Competence)
WHERE NOT EXISTS { (:Formation)-[:ENSEIGNE]->(c) }
RETURN c.code, collect(m.code) AS metiers;

// Q7 - Étudiants similaires (Jaccard)
MATCH (e:Etudiant {id:$id})-[:MAITRISE]->(c)
WITH e, collect(c) AS mes
MATCH (o:Etudiant)-[:MAITRISE]->(c2)
WHERE o <> e
WITH o, mes, collect(c2) AS siennes
WITH o, size([c IN mes WHERE c IN siennes]) AS inter, size(mes) AS a, size(siennes) AS b
WHERE inter > 0
RETURN o.id, round(1.0 * inter / (a + b - inter), 3) AS jaccard
ORDER BY jaccard DESC LIMIT 5;

// Q8 - Et si je changeais de métier ?
MATCH (e:Etudiant {id:$id}), (m:Metier)-[x:EXIGE]->(c)
OPTIONAL MATCH (e)-[k:MAITRISE]->(c)
WITH m, c, x, coalesce(k.niveau,0) AS actuel
RETURN m.intitule, count(c) AS exigees,
       count(CASE WHEN actuel >= x.niveau THEN 1 END) AS deja_acquises,
       collect(CASE WHEN actuel < x.niveau THEN c.code END) AS lacunes
ORDER BY deja_acquises DESC LIMIT 5;

// Q9 - Formations suivies par les étudiants qui visent le même métier
MATCH (e:Etudiant {id:$id})-[:VISE]->(m)<-[:VISE]-(o:Etudiant)-[:A_SUIVI]->(f)
WHERE o <> e AND NOT (e)-[:A_SUIVI]->(f)
RETURN f.code, f.titre, count(DISTINCT o) AS nb_etudiants
ORDER BY nb_etudiants DESC LIMIT 5;

// Q10 - Compétences communes à deux métiers
MATCH (:Metier {code:'M-DA'})-[:EXIGE]->(c)<-[:EXIGE]-(:Metier {code:'M-DS'})
RETURN collect(c.code) AS communes;
