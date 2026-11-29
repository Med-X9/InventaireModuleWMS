# API Mobile — documentation

Préfixe de toutes les routes : `/mobile/api/`
Couvre trois configurations d'inventaire : **GENERAL**, **MAGASIN à 1 comptage**, **MAGASIN à 3 comptages**.

---

## 1. Généralités

### Authentification
JWT. Après `auth/login/`, envoyer sur chaque appel :

```
Authorization: Bearer <access>
```

### Enveloppe des réponses

```json
{ "success": true,  "message": "…", "data": { … } }
{ "success": false, "message": "…", "errors": ["…"], "error_type": "…" }
```

### Droits (groupes)

| Groupe | Accès |
|---|---|
| `admin` | toutes les API mobile |
| `operateur` | toutes sauf `job/{id}/results/` et `…/jobs/both-countings-terminated/` |
| aucun groupe | refusé (403) sur les API `assignment/*` et `job/{id}/close/*` |

`counting-detail`, `sync/data`, `inventory`, `products`, `stocks`, `persons`, `devices/heartbeat` n'exigent que d'être authentifié.

---

## 2. Les trois configurations

### 2.1 Vue d'ensemble

| | GENERAL | MAGASIN, 1 comptage | MAGASIN, 3 comptages |
|---|---|---|---|
| Comptages configurés | 3 (4e, 5e, … lancés à la demande) | 1 | 3 (4e, 5e, … lancés à la demande) |
| Modes (`count_mode`) | `en vrac`, `par article`, `image de stock` (1er seulement) | `par article` (l'API accepte aussi `en vrac`) | `en vrac` ×3 (l'API accepte aussi `par article`) |
| Équipes par job | 2 (une par comptage) | 1 | 2 (comptages 1 et 2) |
| Écart calculé sur | produit + emplacement | produit + emplacement | **emplacement** (total tous articles) |
| Résultat final | consensus entre comptages | quantité du comptage unique | consensus des **totaux** par emplacement |
| `inventory_context.inventory_type` renvoyé par `counting-detail` | `GENERAL` | `MAGASIN` | **`GENERAL`** (stratégie multi-comptages) |
| `final_result_strategy` | `general` | `single` | `general` |

### 2.2 Type de saisie d'un comptage : `count_type`

Champ ajouté à chaque comptage de `sync/data/`. Le mobile lit **`count_mode` d'abord, puis `count_type`**.

| `count_mode` | `count_type` | Écran à afficher |
|---|---|---|
| `par article` | `PAR_ARTICLE` | scan emplacement + article, saisie quantité (options lot, DLC, série, variante selon la configuration) |
| `image de stock` | `IMAGE_STOCK` | aucun écran de saisie : instantané du stock importé côté web |
| `en vrac` | `QTE_ARTICLE` | saisie quantité **par article** (`product_id` obligatoire) |
| `en vrac` | `QTE_EMPLACEMENT` | saisie du **total de l'emplacement** (sans `product_id`) |
| `en vrac` | `SCAN_UNITE` | scan par unité (`unit_scanned` vrai) |

Règle de calcul de `count_type` en vrac :
- `unit_scanned` vrai → `SCAN_UNITE` ;
- sinon, **MAGASIN à plusieurs comptages** : comptage d'ordre 2 → `QTE_EMPLACEMENT`, les autres (1er, 3e, 4e, …) → `QTE_ARTICLE` ;
- sinon (GENERAL, TOURNANT, MAGASIN à 1 comptage) → `QTE_EMPLACEMENT`.

### 2.3 Comptages renvoyés par configuration

**GENERAL** — exemples de combinaisons (formulaire web) :

| Combinaison | Comptage 1 | Comptage 2 | Comptage 3 |
|---|---|---|---|
| A | `image de stock` / `IMAGE_STOCK` | `par article` / `PAR_ARTICLE` | `par article` / `PAR_ARTICLE` |
| B | `image de stock` / `IMAGE_STOCK` | `en vrac` / `QTE_EMPLACEMENT` ou `SCAN_UNITE` | identique au 2e |
| C | `par article` | `par article` | `par article` |
| D | `en vrac` | `en vrac` | `en vrac` |

**MAGASIN, 1 comptage** : comptage 1 = `par article` / `PAR_ARTICLE`.

**MAGASIN, 3 comptages** :

| Comptage | `count_mode` | `count_type` | Saisie |
|---|---|---|---|
| 1 | `en vrac` | `QTE_ARTICLE` | quantité par article |
| 2 | `en vrac` | `QTE_EMPLACEMENT` | total de l'emplacement |
| 3 | `en vrac` | `QTE_ARTICLE` | quantité par article (lancé si 1 ≠ 2) |

Les comptages 4, 5, … reprennent la configuration du comptage 3.

---

## 3. Cycle de vie d'un assignment

```
EN ATTENTE → AFFECTE → PRET → TRANSFERT → ENTAME ⇄ BLOQUE → TERMINE
   (web)       (web)    (web)    (web)    (mobile)  (mobile)  (mobile)
```

- Les statuts jusqu'à `TRANSFERT` sont posés par le web. Le mobile prend la main à `TRANSFERT`.
- Un comptage supplémentaire (3e, 4e, …) est lancé par le web ; son assignment est créé directement au statut `TRANSFERT`.
- **Limite d'assignments `ENTAME`** par utilisateur et par inventaire : valeur `Inventory.max_entame_assignments`, sinon **2** par défaut (`MOBILE_MAX_ENTAME_ASSIGNMENTS_PER_INVENTORY`). Valable pour les trois configurations.

---

## 4. Référence des routes

### 4.1 Authentification

| Méthode | Route | Corps | Réponse `data` |
|---|---|---|---|
| POST | `auth/login/` | `{ "username", "password" }` | `{ success, access, refresh, user: { user_id, nom, prenom, groupes[] } }` |
| POST | `auth/refresh/` | `{ "refresh_token" }` | `{ success, token }` |
| POST | `auth/logout/` | — | `{ success }` |

### 4.2 Données de référence

| Méthode | Route | Rôle |
|---|---|---|
| GET | `inventory/` | Inventaires `EN REALISATION` où l'utilisateur est affecté, avec leurs magasins |
| GET | `sync/data/` | Jobs, assignments et comptages de l'utilisateur (paramètre optionnel `inventory_id`) |
| GET | `products/`, `products/all/` | Produits en fichier CSV ou Excel (de l'utilisateur / tous) |
| GET | `stocks/` | Stock de l'utilisateur |
| GET | `persons/` | Personnes (signataires de clôture) |
| POST | `devices/heartbeat/` | Signal du PDA : `{ device_id, battery_level?, is_charging?, app_version?, warehouse_id?, inventory_id? }` |

#### `GET products/` et `GET products/all/` — **fichiers**, pas du JSON

Ces deux routes renvoient un fichier à télécharger.

| Route | Contenu | Paramètres |
|---|---|---|
| `products/` | produits du compte de l'utilisateur | `export_format` = `csv` (défaut) ou `excel` |
| `products/all/` | tous les produits | `export_format` = `csv` ou `excel` ; `status` = `ACTIVE` (défaut), `INACTIVE` ou `all` |

Colonnes de `products/` : `web_id`, `product_name`, `product_code`, `internal_product_code`, `family_name`, `is_variant`, `n_lot`, `n_serie`, `dlc`, `numeros_serie`, `created_at`, `updated_at`.

#### `GET stocks/` (JSON)

```json
{ "success": true, "message": "Stocks récupérés avec succès",
  "data": { "stocks": [ {
    "web_id": 1, "reference": "STK-…",
    "location_reference": "A-01-001", "location_id": 7,
    "product_name": "…", "product_id": 4,
    "quantity_available": 10, "quantity_reserved": 0,
    "quantity_in_transit": 0, "quantity_in_receiving": 0,
    "unit_name": "…", "unit_id": 1,
    "inventory_reference": "INV-…", "inventory_id": 1,
    "created_at": "…", "updated_at": "…"
  } ] } }
```

Sans stock : `data.stocks = []` et message « Aucun stock trouvé ». Erreurs : 404 `USER_NOT_FOUND` / `ACCOUNT_NOT_FOUND`.

#### `GET persons/` (JSON)

```json
{ "success": true, "message": "Personnes récupérées avec succès",
  "data": [ { "id": 9, "numero": "…" }, { "id": 10, "numero": "…" } ] }
```

Seuls l'`id` et le `numero` sont renvoyés (ni nom ni prénom). Les `id` servent au champ `personnes` de la clôture.

#### `GET inventory/`

```json
{ "success": true, "data": { "inventories": [ {
  "web_id": 1, "reference": "INV-…", "label": "…", "status": "EN REALISATION",
  "inventory_type": "MAGASIN",
  "date": "…", "en_realisation_status_date": "…", "created_at": "…", "updated_at": "…",
  "warehouses": [ { "web_id": 3, "reference": "WH-…", "warehouse_name": "…",
                    "warehouse_type": "…", "status": "…", "description": "…", "address": "…" } ]
} ] } }
```

Un inventaire sans magasin concerné pour l'utilisateur n'est pas renvoyé.

#### `GET sync/data/`

```json
{ "success": true, "data": {
  "jobs": [ {
    "web_id": 10, "reference": "JOB-…", "status": "ENTAME", "inventory_web_id": 1,
    "warehouses": [ { "id": 3, "name": "…", "reference": "WH-…" } ],
    "en_attente_date": null, "affecte_date": null, "pret_date": null, "transfert_date": null,
    "entame_date": null, "valide_date": null, "termine_date": null,
    "created_at": "…", "updated_at": "…",
    "job_detail_web_id": 55, "job_detail_reference": "JD-…", "job_detail_status": "EN ATTENTE",
    "location_web_id": 7, "location_reference": "A-01-002", "counting_web_id": 20
  } ],
  "assignments": [ {
    "web_id": 30, "reference": "ASG-…", "status": "TRANSFERT", "job_web_id": 10,
    "personne_web_id": null, "personne_two_web_id": null, "counting_web_id": 20,
    "session_web_id": 5, "transfert_date": "…", "entame_date": null, "affecte_date": "…",
    "pret_date": "…", "date_start": "…", "created_at": "…", "updated_at": "…"
  } ],
  "countings": [ {
    "web_id": 20, "reference": "CNT-…", "order": 1,
    "count_mode": "en vrac", "count_type": "QTE_ARTICLE",
    "unit_scanned": false, "entry_quantity": true, "is_variant": false,
    "n_lot": false, "n_serie": false, "dlc": false,
    "show_product": false, "stock_situation": false, "quantity_show": false,
    "inventory_web_id": 1, "created_at": "…", "updated_at": "…"
  } ]
} }
```

- Une ligne de `jobs` par emplacement (`job_detail`) : seuls les job details `EN ATTENTE` liés aux assignments `TRANSFERT` ou `ENTAME` de l'utilisateur sont renvoyés.
- `count_type` : voir § 2.2 (jamais `null`).

### 4.3 Assignments

| Méthode | Route | Corps | Effet |
|---|---|---|---|
| POST | `assignment/{assignment_id}/status/` | aucun (le statut cible est toujours `ENTAME`) | Lance l'assignment : assignment **et** job passent `ENTAME` |
| POST | `assignment/{assignment_id}/block/` | aucun | `ENTAME` → `BLOQUE` |
| POST | `assignment/{assignment_id}/unblock/` | aucun | `BLOQUE` → `ENTAME` (mêmes contrôles de limite) |
| POST | `job/{job_id}/close/{assignment_id}/` | `{ "personnes": [id1, id2?] }` (1 ou 2 personnes) | Clôture : assignment `TERMINE` ; job `TERMINE` si tous ses assignments sont terminés **et** tous ses écarts sont résolus |

Droits : groupe `admin` ou `operateur`. L'utilisateur est lu dans le jeton : il doit être l'équipe affectée à l'assignment.

Réponse `status` / `block` / `unblock` (`data`) :

```json
{ "assignment": { "id": 49, "reference": "…", "status": "ENTAME", "updated_at": "…" },
  "job":        { "id": 1,  "reference": "…", "status": "ENTAME", "updated_at": "…" },
  "message": "Assignment et job mis à jour vers le statut ENTAME" }
```

Réponse `close` (`data`) : `job { id, reference, status, termine_date, total_emplacements, closed }`, `assignment { id, reference, status }`, `personnes[]`, `job_closure_status { all_assignments_terminated, all_ecarts_resolved, job_closed }`, `counting_detail_sync`, `pdf_generation`.

Erreurs fréquentes :

| Code | Cas |
|---|---|
| 400 | transition de statut non autorisée ; assignment déjà entamé ; **limite d'assignments `ENTAME` atteinte** (message : « … Maximum autorisé : N ») |
| 403 | utilisateur non affecté à l'assignment, ou sans groupe `admin`/`operateur` |
| 404 | assignment ou job introuvable |

### 4.4 Saisies : `POST job/{job_id}/counting-detail/`

Corps : un tableau de saisies (un objet seul est accepté). Traitement par lot, **tout ou rien** : si une ligne est invalide, aucune n'est enregistrée.

```json
[ { "counting_id": 20, "location_id": 7, "assignment_id": 30,
    "quantity_inventoried": 10, "product_id": 4,
    "dlc": "2026-12-31", "n_lot": "LOT123",
    "numeros_serie": [ { "n_serie": "NS001" } ] } ]
```

| Champ | Obligatoire | Remarque |
|---|---|---|
| `counting_id`, `location_id`, `assignment_id`, `quantity_inventoried` | oui | l'emplacement doit avoir un job detail pour ce comptage |
| `product_id` | selon `count_type` | voir ci-dessous |
| `dlc`, `n_lot`, `numeros_serie` | selon la configuration du comptage et du produit | mode `par article` |

**Règles par `count_type`**

| `count_type` | `product_id` | Contenu d'une ligne |
|---|---|---|
| `PAR_ARTICLE` | obligatoire | 1 ligne par article et par emplacement |
| `QTE_ARTICLE` | **obligatoire** (sinon refus : « Le produit est obligatoire pour une saisie quantité par article ») | 1 ligne par article et par emplacement |
| `QTE_EMPLACEMENT` | à omettre | 1 ligne par emplacement, quantité totale |
| `SCAN_UNITE` | non imposé | quantité scannée |

**Réécriture (upsert)** : renvoyer une saisie pour la même clé (comptage, emplacement, produit) met la ligne à jour, sans doublon.

Réponse :

```json
{ "success": true, "total_processed": 63, "successful": 63, "failed": 0,
  "results": [ { "index": 0, "data": { … },
                 "result": { "comptage_sequence": { "id", "reference", "sequence_number",
                                                    "quantity", "ecart_with_previous",
                                                    "needs_resolution", "ecart_value" },
                             "ecart_comptage": { "id", "reference", "resolved", "final_result" } } } ],
  "errors": [],
  "inventory_context": { "inventory_id": 1, "inventory_type": "GENERAL",
                         "final_result_strategy": "general" } }
```

En cas d'échec : `success: false`, `errors[] { index, data, error }`, `message: « Transaction annulée … »`.

### 4.5 Résultats (groupe `admin` uniquement)

| Méthode | Route | Rôle |
|---|---|---|
| GET | `job/{job_id}/results/` | Résultats du magasin du job. **MAGASIN à 3 comptages : une ligne par emplacement** |
| GET | `inventory/{inventory_id}/warehouse/{warehouse_id}/jobs/both-countings-terminated/` | Jobs dont les comptages 1 et 2 sont terminés |

### 4.6 N-ième comptage : comptages précédents en écart (groupes `admin`, `operateur`)

| Méthode | Route | Rôle |
|---|---|---|
| GET | `inventory/{inventory_id}/previous-countings-ecarts/?counting_order=N` | Pour chaque job de la session au 3e comptage ou plus : `CountingDetail` du 1er et du 2e comptage, lignes en écart seulement |

Détail : [API_MOBILE_PREVIOUS_COUNTINGS_ECARTS.md](API_MOBILE_PREVIOUS_COUNTINGS_ECARTS.md).

---

## 5. Calcul de l'écart et du résultat final

Une séquence est créée par comptage. `ecart_with_previous = |quantité − quantité précédente|`.

Règle du résultat final (`final_result`) :
1. moins de 2 comptages → vide ;
2. si la dernière quantité égale **l'une** des précédentes → c'est le résultat ;
3. 2 comptages différents → vide (comptage suivant à lancer) ;
4. plus de 2 comptages et dernière quantité différente de toutes les autres → vide (résolution manuelle).

| | GENERAL, MAGASIN 1 comptage | MAGASIN 3 comptages |
|---|---|---|
| Une séquence par | produit + emplacement + comptage | **emplacement + comptage** |
| Quantité de la séquence | quantité de la ligne | **somme** des lignes du comptage sur l'emplacement |
| Résultat final | par produit | **total de l'emplacement** ; quantité par article reprise des lignes du premier comptage « par article » dont le total égale le résultat |

MAGASIN à 1 comptage : le résultat final est renseigné dès la première saisie (quantité du comptage unique).

### Exemple MAGASIN, 3 comptages — emplacement A-01-004

| Comptage | Type | Saisie | Total |
|---|---|---|---|
| 1 | `QTE_ARTICLE` | contour des yeux 10, crème hydratante 2, gel nettoyant 2 | 14 |
| 2 | `QTE_EMPLACEMENT` | total de l'emplacement | 15 |

Écart 1 → résultat final **vide**, 3e comptage à lancer (côté web). Si le 3e comptage total vaut 15, le résultat est 15 et les quantités par article viennent du comptage 3.

---

## 6. Scénarios de bout en bout

### GENERAL (3 comptages, puis 4e, 5e, … si écart)
1. `auth/login/` → `sync/data/` (jobs, assignments, comptages, `count_type`).
2. Pour chaque comptage de l'utilisateur : `POST assignment/{id}/status/` (→ `ENTAME`).
3. Saisies : `POST job/{id}/counting-detail/` selon `count_mode` / `count_type`.
4. `POST job/{id}/close/{assignment_id}/` avec 1 ou 2 personnes.
5. Les emplacements en écart sont relancés par le web (3e, 4e, 5e, 6e, …) : le nouvel assignment apparaît en `TRANSFERT` dans `sync/data/`, puis même séquence 2 → 4.

### MAGASIN, 1 comptage
Même séquence que GENERAL, avec un seul comptage `par article` (`PAR_ARTICLE`) ; pas de comptage 2 ni de 3e comptage ; le résultat est final dès la saisie.

### MAGASIN, 3 comptages
1. `sync/data/` → 3 comptages en vrac : `QTE_ARTICLE`, `QTE_EMPLACEMENT`, `QTE_ARTICLE`.
2. Équipe du comptage 1 : saisie **par article** (`product_id` obligatoire), puis clôture.
3. Équipe du comptage 2 : saisie du **total par emplacement** (sans `product_id`), puis clôture.
4. Totaux égaux → résultat final immédiat. Sinon le web lance le comptage 3 (`QTE_ARTICLE`) sur les emplacements en écart ; l'équipe saisit les quantités par article.

---

## 7. Récapitulatif des différences pour le développeur mobile

| Sujet | GENERAL | MAGASIN 1 comptage | MAGASIN 3 comptages |
|---|---|---|---|
| Lire `count_type` pour choisir l'écran | oui (`PAR_ARTICLE`, `QTE_EMPLACEMENT`, `SCAN_UNITE`, `IMAGE_STOCK`) | oui | oui (`QTE_ARTICLE`, `QTE_EMPLACEMENT`) |
| `product_id` sur la saisie | selon le type | obligatoire (`PAR_ARTICLE`) | obligatoire pour `QTE_ARTICLE`, à omettre pour `QTE_EMPLACEMENT` |
| Équipes par job | 2 | 1 | 2 (+ une pour chaque comptage lancé) |
| Résultat visible côté mobile (`results`, admin) | par produit | par produit | par emplacement |
| Limite de lancements `ENTAME` | 2 par défaut | 2 par défaut | 2 par défaut |
