# API mobile — comptages précédents en écart (N-ième comptage)

Route : `GET /mobile/api/inventory/{inventory_id}/previous-countings-ecarts/`

Pour un PDA qui fait un **3e comptage ou plus**, renvoie, pour chaque job qui lui est affecté,
les saisies (`CountingDetail`) du **1er** et du **2e** comptage, **uniquement pour les lignes
en écart**. L'équipe voit ainsi ce qui a été compté avant, là où les deux premiers comptages
ne sont pas d'accord.

Voir aussi [API_MOBILE.md](API_MOBILE.md) (authentification, enveloppe des réponses, droits).

---

## 1. Accès

| Élément | Valeur |
|---|---|
| Méthode | `GET` |
| Authentification | `Authorization: Bearer <access>` (jeton de `auth/login/`) |
| Groupes autorisés | `admin`, `operateur` |
| Sans groupe mobile | `403` |

La session est l'utilisateur connecté : seuls ses propres assignments sont renvoyés.

## 2. Paramètres

| Paramètre | Où | Obligatoire | Description |
|---|---|---|---|
| `inventory_id` | chemin | oui | Inventaire |
| `counting_order` | query | non | Ordre du comptage, `>= 3`. Absent : tous les comptages `>= 3` de la session |

## 3. Règles

1. **Jobs** : assignments de la session dans l'inventaire, au comptage `counting_order`
   (ou à tout comptage `>= 3`). Tous statuts confondus (`assignment_status` est renvoyé).
2. **Emplacements** : seulement ceux à recompter, c'est-à-dire ceux du `JobDetail` du job
   pour le comptage N.
3. **Lignes en écart** : quantité du 1er comptage ≠ quantité du 2e comptage.
   Une ligne absente d'un des deux comptages vaut `0`.
4. **Mode d'écart** (`ecart_mode`), selon l'inventaire :

| `ecart_mode` | Inventaire | Une ligne = | Quantités comparées |
|---|---|---|---|
| `article_emplacement` | GENERAL (et MAGASIN à 1 comptage) | un article sur un emplacement | quantité de l'article au 1er et au 2e comptage |
| `emplacement` | MAGASIN à plusieurs comptages (en vrac) | un emplacement | total de l'emplacement au 1er et au 2e comptage ; `product_id` = `null` |

`ecart = quantity_2 - quantity_1`.

## 4. Réponse `200`

```json
{
  "success": true,
  "message": "Comptages précédents en écart récupérés",
  "data": {
    "inventory_id": 35,
    "ecart_mode": "article_emplacement",
    "count": 1,
    "jobs": [
      {
        "job_id": 12,
        "job_reference": "JOB-0006",
        "assignment_id": 88,
        "assignment_status": "ENTAME",
        "counting_order": 3,
        "lines_count": 1,
        "lines": [
          {
            "location_id": 5,
            "location_reference": "AAA001001",
            "product_id": 40,
            "product_reference": "PRD-1A2B3C4D",
            "product_barcode": "6110000000413",
            "product_internal_code": "TBA380T3",
            "product_description": "Contacteur",
            "quantity_1": 5,
            "quantity_2": 3,
            "ecart": -2,
            "counting_details_1": [
              {
                "id": 101,
                "reference": "CD-…",
                "counting_order": 1,
                "quantity_inventoried": 5,
                "product_id": 40,
                "product_reference": "PRD-1A2B3C4D",
                "product_barcode": "6110000000413",
                "product_internal_code": "TBA380T3",
                "product_description": "Contacteur",
                "dlc": null,
                "n_lot": null
              }
            ],
            "counting_details_2": [
              { "id": 140, "counting_order": 2, "quantity_inventoried": 3, "…": "…" }
            ]
          }
        ]
      }
    ]
  }
}
```

### Champs

| Champ | Type | Description |
|---|---|---|
| `data.ecart_mode` | string | `article_emplacement` ou `emplacement` (voir §3) |
| `data.count` | int | Nombre de jobs |
| `jobs[].counting_order` | int | Comptage N affecté à la session pour ce job |
| `jobs[].lines` | array | Lignes en écart ; vide si aucun écart sur les emplacements à recompter |
| `lines[].quantity_1` / `quantity_2` | int | Quantité au 1er / 2e comptage (`0` si absente) |
| `lines[].ecart` | int | `quantity_2 - quantity_1` |
| `lines[].counting_details_1` / `_2` | array | Saisies brutes du 1er / 2e comptage pour la ligne (vide si absente) |

En mode `emplacement`, `counting_details_1` contient en général les saisies par article
(1er comptage par article) et `counting_details_2` la saisie de l'emplacement
(2e comptage par emplacement, `product_id` = `null`).

## 5. Erreurs

| Code | `error_type` | Cas |
|---|---|---|
| `400` | `VALIDATION_ERROR` | `counting_order` n'est pas un entier, ou `< 3` |
| `401` | — | Jeton absent ou invalide |
| `403` | — | Utilisateur sans groupe `admin` / `operateur` |
| `404` | `INVENTORY_NOT_FOUND` | Inventaire inexistant |
| `500` | `INTERNAL_ERROR` | Erreur inattendue |

## 6. Exemple

GENERAL, emplacement `AAA001001` : article A compté 7 puis 7, article B compté 5 puis 3,
3e comptage lancé pour la session :

```
GET /mobile/api/inventory/35/previous-countings-ecarts/?counting_order=3
```

→ un job, une seule ligne : l'article B (`quantity_1 = 5`, `quantity_2 = 3`, `ecart = -2`).
L'article A n'apparaît pas (pas d'écart).

## 7. Implémentation

| Couche | Fichier |
|---|---|
| Vue | `apps/mobile/views/job/previous_countings_view.py` |
| Service | `apps/mobile/services/previous_counting_service.py` |
| Repository | `apps/mobile/repositories/previous_counting_repository.py` (3 requêtes, quel que soit le nombre de jobs) |
| Stratégies | `apps/mobile/usecases/previous_counting_ecart_strategies.py` + `apps/mobile/interfaces/previous_counting_ecart_strategy_interface.py` |
| Tests | `apps/mobile/tests/test_previous_countings_ecarts_api.py` |
