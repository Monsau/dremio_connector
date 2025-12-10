# Hiérarchie Multi-Niveaux dans le Connecteur Dremio

## 🎯 Objectif

Le connecteur Dremio a été modifié pour gérer **une hiérarchie à plusieurs niveaux** sans limitation de profondeur, en respectant la structure complète des Spaces et Folders Dremio.

## 📊 Mapping de la Hiérarchie

### Structure Dremio → OpenMetadata

| Niveau Dremio | Élément OpenMetadata | Exemple |
|---------------|---------------------|---------|
| **Space/Source** (Niveau 1) | **Database** | `RAF` |
| **Folders** (Niveaux 2+) | **Schema** (chemin complet) | `Parcours de recouvrement amiable Employeurs.indus` |
| **Dataset** (Niveau N) | **Table** | `AC-CONTROLE.BRZ-opc` |

### Exemple Concret

```
RAF (Space)                                    → Database: RAF
├── Parcours (Sous-Domaine/Folder niveau 2)   → Schema: Parcours
│   ├── indus (Folder niveau 3)                → Schema: Parcours.indus
│   │   └── table1 (Dataset)                   → Table: RAF.Parcours.indus.table1
│   ├── selfbi (Folder niveau 3)               → Schema: Parcours.selfbi
│   │   ├── reports (Folder niveau 4)          → Schema: Parcours.selfbi.reports
│   │   │   └── table2 (Dataset)               → Table: RAF.Parcours.selfbi.reports.table2
│   │   └── table3 (Dataset)                   → Table: RAF.Parcours.selfbi.table3
│   └── lab (Folder niveau 3)                  → Schema: Parcours.lab
```

## 🔧 Modifications Techniques

### 1. `get_database_schema_names()` - Découverte des Schémas

**Avant** : Ne récupérait que les folders de niveau 2
```python
# Ancien code (limité à niveau 2)
for child in children:
    if len(child_path) >= 2:
        schema_name = child_path[1]  # Seulement niveau 2
        yield schema_name
```

**Après** : Explore récursivement tous les niveaux
```python
# Nouveau code (tous niveaux)
all_resources = self.dremio_client.discover_all_resources()
schema_paths = set()

for resource in all_resources:
    path = resource.get('path', [])
    
    # Pour les folders : chemin complet avec points
    if res_type in ['folder', 'home'] and len(path) >= 2:
        schema_name = ".".join(path[1:])  # Ex: "Parcours.indus.subfolder"
        schema_paths.add(schema_name)
    
    # Pour les datasets : extraire le schema du chemin parent
    elif res_type == 'dataset' and len(path) > 2:
        schema_name = ".".join(path[1:-1])  # Chemin parent
        schema_paths.add(schema_name)

for schema_path in sorted(schema_paths):
    yield schema_path
```

**Avantages** :
- ✅ Capture tous les niveaux de folders
- ✅ Crée un schema unique pour chaque chemin complet
- ✅ Gère les datasets sans folder (schema "default")

### 2. `get_tables_name_and_type()` - Découverte des Tables

**Avant** : Utilisait l'API avec un chemin simple
```python
schema_path_str = f"{current_source}/{current_schema}"
schema_details = self.dremio_client.get_catalog_item(schema_path_str)
```

**Après** : Filtre les datasets par correspondance de schema
```python
all_resources = self.dremio_client.discover_all_resources()

for resource in all_resources:
    if res_type == 'dataset':
        # Calculer le schema de cette table
        if len(path) > 2:
            table_schema = ".".join(path[1:-1])  # Ex: "Parcours.indus"
        
        # Vérifier si elle appartient au schema actuel
        if table_schema == current_schema:
            table_name = path[-1]
            yield (table_name, om_type)
```

**Avantages** :
- ✅ Identifie correctement les tables à n'importe quelle profondeur
- ✅ Associe chaque table au bon schema
- ✅ Gère les cas limites (tables directes sous source)

### 3. `yield_table()` - Création des Tables

**Avant** : Chemin simple sans tenir compte de la hiérarchie
```python
table_path_str = f"{current_source}/{current_schema}/{table_name}"
```

**Après** : Construit le chemin complet en décomposant le schema
```python
if current_schema == "default":
    table_path_list = [current_source, table_name]
else:
    schema_parts = current_schema.split(".")  # Split "Parcours.indus.reports"
    table_path_list = [current_source] + schema_parts + [table_name]

table_path_str = "/".join(table_path_list)
# Résultat: "RAF/Parcours/indus/reports/table_name"
```

**Avantages** :
- ✅ Récupère le schéma exact de la table depuis Dremio
- ✅ Gère n'importe quel niveau de profondeur
- ✅ Extrait correctement les colonnes

## 📈 Résultats dans OpenMetadata

### Vue dans l'Interface

Après ingestion, vous verrez dans OpenMetadata :

```
📦 Service: dremio_service
  └── 📁 Database: RAF
      ├── 📂 Schema: Parcours
      │   └── (pas de tables directes)
      ├── 📂 Schema: Parcours.indus
      │   ├── 📄 Table: table1
      │   └── 📄 Table: table2
      ├── 📂 Schema: Parcours.selfbi
      │   ├── 📄 Table: table3
      │   └── 📄 Table: table4
      ├── 📂 Schema: Parcours.selfbi.reports
      │   └── 📄 Table: table5
      └── 📂 Schema: default
          └── 📄 Table: table_root (si table directe sous RAF)
```

### FQN (Fully Qualified Names)

```
dremio_service.RAF.Parcours.indus.table1
dremio_service.RAF.Parcours.selfbi.reports.table5
```

## 🚀 Utilisation

### Configuration YAML

Aucun changement nécessaire dans la configuration ! Le connecteur détecte automatiquement la hiérarchie :

```yaml
source:
  type: dremio
  serviceName: dremio_service
  serviceConnection:
    config:
      type: Dremio
      connectionOptions:
        url: http://localhost:9047
        username: admin
        password: admin123
```

### Exécution

```bash
metadata ingest -c /path/to/dremio_config.yaml
```

### Logs Attendus

```
🔍 Getting schemas for source: RAF (exploring all levels)
🗂️  Found folder schema: Parcours (depth: 2)
🗂️  Found folder schema: Parcours.indus (depth: 3)
🗂️  Found folder schema: Parcours.selfbi (depth: 3)
🗂️  Found folder schema: Parcours.selfbi.reports (depth: 4)
📊 Total unique schemas found: 4

🔍 Getting tables for RAF.Parcours.indus
📋 Table: table1 (schema: Parcours.indus, type: Regular)
📊 Total tables in Parcours.indus: 1

📋 Creating table: table1 in RAF.Parcours.indus
  Full Dremio path: RAF/Parcours/indus/table1
  ├─ Column: id (INTEGER -> INT)
  ├─ Column: name (VARCHAR -> VARCHAR)
```

## 🎯 Cas d'Usage Supportés

### 1. Hiérarchie Simple (2 niveaux)
```
Space → Folder → Table
RAF → indus → table1
```
→ `dremio_service.RAF.indus.table1`

### 2. Hiérarchie Moyenne (3-4 niveaux)
```
Space → Sous-Domaine → Folder → Table
RAF → Parcours → indus → table1
```
→ `dremio_service.RAF.Parcours.indus.table1`

### 3. Hiérarchie Profonde (5+ niveaux)
```
Space → SD1 → SD2 → Folder → SubFolder → Table
RAF → Parcours → Recouvrement → Amiable → Employeurs → indus → table1
```
→ `dremio_service.RAF.Parcours.Recouvrement.Amiable.Employeurs.indus.table1`

### 4. Tables Directes (1 niveau)
```
Space → Table
RAF → table_root
```
→ `dremio_service.RAF.default.table_root`

## ✅ Avantages

1. **Flexibilité** : Aucune limitation de profondeur
2. **Fidélité** : Respecte exactement la structure Dremio
3. **Lisibilité** : Les chemins complets sont préservés
4. **Compatibilité** : Fonctionne avec toutes les structures existantes
5. **Performance** : Une seule découverte pour tous les niveaux

## 🔍 Vérification

Pour vérifier que la hiérarchie est correctement capturée :

1. **Via l'API OpenMetadata**
```bash
curl http://localhost:8585/api/v1/databases/name/dremio_service.RAF
curl http://localhost:8585/api/v1/databaseSchemas/name/dremio_service.RAF.Parcours.indus
```

2. **Via l'Interface Web**
- Aller dans "Databases"
- Sélectionner "dremio_service"
- Vérifier la présence de tous les schemas avec chemins complets

3. **Via les Logs**
- Chercher les lignes `Found folder schema:` avec la profondeur
- Vérifier `Total unique schemas found`

## 🐛 Dépannage

### Schemas manquants
- Vérifier que les folders contiennent bien des datasets
- Les folders vides ne sont créés que s'ils contiennent des tables

### Chemins incorrects
- Vérifier les logs : `Full Dremio path: ...`
- Comparer avec la structure visible dans Dremio UI

### Erreurs de colonnes
- Vérifier que le chemin construit correspond à l'API Dremio
- Tester manuellement avec : `GET /api/v3/catalog/by-path/{path}`

---

**Date de modification** : 2025-12-10  
**Version du connecteur** : 1.9.7+  
**Compatibilité OpenMetadata** : 1.9.7+
