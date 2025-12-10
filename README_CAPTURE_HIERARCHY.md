# Capture de la Hiérarchie Dremio

## 📋 Description

Ce script capture automatiquement **toute la hiérarchie** de vos spaces Dremio, **sans limitation de profondeur**. Il explore récursivement tous les niveaux :

- **Niveau 1**: Spaces (Domaines)
- **Niveau 2+**: Folders/Sous-domaines (autant de niveaux que nécessaire)
- **Niveau N**: Tables (datasets)

## 🚀 Utilisation

### Prérequis

1. Instance Dremio accessible
2. Python 3.x installé
3. Module `requests` installé

### Démarrer Dremio (si local)

```powershell
# Dans le répertoire du projet
docker-compose up -d
```

### Configurer les paramètres de connexion

**Option 1** : Variables d'environnement (recommandé)

```powershell
$env:DREMIO_URL = "http://localhost:9047"
$env:DREMIO_USER = "admin"
$env:DREMIO_PASSWORD = "votre_mot_de_passe"
```

**Option 2** : Modifier directement dans le script `capture_spaces_hierarchy.py` (ligne ~457)

```python
DREMIO_URL = "http://votre-serveur:9047"
DREMIO_USER = "votre_utilisateur"
DREMIO_PASSWORD = "votre_mot_de_passe"
```

### Lancer la capture

```powershell
python capture_spaces_hierarchy.py
```

ou avec l'exécutable Python spécifique :

```powershell
C:/Users/mfons/AppData/Local/Microsoft/WindowsApps/python3.13.exe capture_spaces_hierarchy.py
```

## 📊 Résultats

Le script génère **3 fichiers** avec timestamp :

### 1. `spaces_hierarchy_YYYYMMDD_HHMMSS.json`
Structure complète en JSON avec toutes les métadonnées :
```json
{
  "timestamp": "2025-12-10T20:54:48",
  "spaces": {
    "RAF": {
      "type": "space",
      "children": {
        "Parcours de recouvrement amiable Employeurs": {
          "type": "folder",
          "depth": 2,
          "children": {
            "indus": { ... },
            "selfbi": { ... }
          }
        }
      }
    }
  }
}
```

### 2. `spaces_hierarchy_tree_YYYYMMDD_HHMMSS.txt`
Arbre texte lisible avec symboles Unicode :
```
📁 RAF (Space - Niveau 1)
  ├── 📂 Parcours de recouvrement amiable Employeurs (5 items) [Niveau 2]
  │   ├── 📁 indus (optionnel) [Niveau 3]
  │   ├── 📁 selfbi (optionnel) [Niveau 3]
  │   ├── 📁 lab (optionnel) [Niveau 3]
  │   ├── 📁 public (optionnel) [Niveau 3]
  │   └── 📁 external (optionnel) [Niveau 3]
  ├── 📂 Parcours de recouvrement amiable RG [Niveau 2]
  └── 📂 Parcours de recouvrement forcé [Niveau 2]
```

### 3. `spaces_hierarchy_YYYYMMDD_HHMMSS.md`
Documentation Markdown complète avec :
- Statistiques globales (total spaces, folders, tables, profondeur max)
- Structure détaillée par space
- Détail par space avec profondeur

## 📏 Profondeur

Le script **détecte automatiquement** la profondeur maximale et l'affiche dans les statistiques :

```
📊 STATISTIQUES DE LA HIÉRARCHIE
📁 Total Spaces:                   3
📂 Total Folders:                  45
📄 Total Tables:                   127
📏 Profondeur maximale:            5 niveaux

Détail par Space:
📁 RAF:
   ├─ Folders:       15
   ├─ Tables:        42
   └─ Profondeur:    5 niveaux
```

## 🔧 Dépannage

### Erreur de connexion
```
❌ Erreur authentification: HTTPConnectionPool(host='localhost', port=9047)
```

**Solution** : 
- Vérifier que Dremio est démarré : `docker ps`
- Vérifier l'URL de connexion
- Vérifier les credentials

### Erreur d'encodage Unicode
Les emojis peuvent causer des problèmes sur certains terminaux Windows.

**Solution** : Utilisez PowerShell 7+ ou consultez directement les fichiers générés.

### Docker non démarré
```
error during connect: ... dockerDesktopLinuxEngine: Le fichier spécifié est introuvable.
```

**Solution** : Démarrer Docker Desktop puis relancer

## 📝 Structure des données capturées

Chaque élément de la hiérarchie contient :

- **name** : Nom de l'élément
- **type** : Type (space, folder, dataset)
- **depth** : Profondeur dans l'arborescence
- **id** : Identifiant Dremio
- **full_path** : Chemin complet (ex: "RAF.Parcours.indus.table1")
- **columns** : Nombre de colonnes (pour les tables)
- **children** : Sous-éléments (récursif)

## 🎯 Cas d'usage

Utilisez ce script pour :

1. **Documenter** votre organisation Dremio
2. **Auditer** la structure de vos données
3. **Analyser** la profondeur et complexité
4. **Planifier** la migration vers OpenMetadata
5. **Identifier** les chemins complets des tables

## 📞 Support

En cas de problème, vérifiez :
1. Les logs : `capture_spaces.log`
2. La connexion réseau vers Dremio
3. Les permissions de l'utilisateur Dremio

---

**Note** : Ce script est autonome et ne nécessite pas OpenMetadata pour fonctionner.
