"""
Script pour capturer la hiérarchie des spaces Dremio sur 4 niveaux
Domaine → Sous-Domaine → Folders → Tables

Usage:
    python capture_spaces_hierarchy.py
"""

import json
import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

# Import du client Dremio standalone
sys.path.insert(0, str(Path(__file__).parent))
from dremio_client_standalone import DremioClient

# Configuration du logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('capture_spaces.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class SpaceHierarchyCapture:
    """Capture la hiérarchie des spaces Dremio (tous niveaux)"""
    
    def __init__(self, dremio_url: str, username: str, password: str):
        self.dremio = DremioClient(dremio_url, username, password)
        self.hierarchy = {
            "timestamp": datetime.now().isoformat(),
            "dremio_url": dremio_url,
            "spaces": {}
        }
    
    def connect(self) -> bool:
        """Connexion à Dremio"""
        logger.info("🔌 Connexion à Dremio...")
        if self.dremio.authenticate():
            logger.info("✅ Connecté à Dremio")
            return True
        else:
            logger.error("❌ Échec de connexion")
            return False
    
    def capture_hierarchy(self) -> Dict:
        """
        Capture la hiérarchie complète sans limitation de niveaux
        
        Structure récursive: Space → Folders (N niveaux) → Tables
        """
        logger.info("📸 Capture de la hiérarchie (tous niveaux)...")
        
        # Découvrir toutes les ressources
        resources = self.dremio.discover_all_resources()
        
        logger.info(f"📦 {len(resources)} ressources découvertes")
        
        # Analyser la profondeur maximale
        max_depth = 0
        for resource in resources:
            path = resource.get("path", [])
            if len(path) > max_depth:
                max_depth = len(path)
        
        logger.info(f"📏 Profondeur maximale détectée: {max_depth} niveaux")
        
        # Organiser par hiérarchie avec structure récursive
        for resource in resources:
            path = resource.get("path", [])
            res_type = resource.get("type", "unknown")
            
            if not path:
                continue
            
            # Niveau 1: Space (toujours la racine)
            space_name = path[0]
            
            if space_name not in self.hierarchy["spaces"]:
                self.hierarchy["spaces"][space_name] = {
                    "type": "space" if res_type == "space" else "container",
                    "id": resource.get("id"),
                    "children": {},
                    "tables": [],
                    "path": [space_name],
                    "depth": 1
                }
            
            # Pour les chemins plus profonds, créer la structure récursive
            if len(path) > 1:
                self._add_to_hierarchy(
                    self.hierarchy["spaces"][space_name]["children"],
                    path[1:],  # Reste du chemin
                    resource,
                    current_depth=2,
                    full_path=path
                )
            elif res_type == "dataset":
                # Dataset directement sous le space
                self.hierarchy["spaces"][space_name]["tables"].append({
                    "name": path[-1],
                    "id": resource.get("id"),
                    "columns": len(resource.get("columns", [])),
                    "full_path": ".".join(path),
                    "depth": 1
                })
        
        logger.info("✅ Hiérarchie capturée")
        return self.hierarchy
    
    def _add_to_hierarchy(self, parent: Dict, path: List[str], resource: Dict, current_depth: int, full_path: List[str]):
        """
        Ajoute une ressource de manière récursive dans la hiérarchie
        
        Args:
            parent: Dictionnaire parent où ajouter l'élément
            path: Chemin restant à parcourir
            resource: Ressource complète avec métadonnées
            current_depth: Profondeur actuelle
            full_path: Chemin complet depuis la racine
        """
        if not path:
            return
        
        current_name = path[0]
        res_type = resource.get("type", "unknown")
        
        # Si c'est le dernier élément du chemin
        if len(path) == 1:
            if res_type == "dataset":
                # C'est une table
                if current_name not in parent:
                    parent[current_name] = {
                        "type": "dataset",
                        "id": resource.get("id"),
                        "columns": len(resource.get("columns", [])),
                        "full_path": ".".join(full_path),
                        "depth": current_depth,
                        "is_table": True
                    }
            else:
                # C'est un folder terminal
                if current_name not in parent:
                    parent[current_name] = {
                        "type": res_type,
                        "id": resource.get("id"),
                        "children": {},
                        "tables": [],
                        "full_path": ".".join(full_path),
                        "depth": current_depth,
                        "is_table": False
                    }
        else:
            # Élément intermédiaire (folder)
            if current_name not in parent:
                parent[current_name] = {
                    "type": res_type if res_type in ["folder", "home"] else "folder",
                    "id": resource.get("id", ""),
                    "children": {},
                    "tables": [],
                    "full_path": ".".join(full_path[:current_depth]),
                    "depth": current_depth,
                    "is_table": False
                }
            
            # Continuer récursivement
            self._add_to_hierarchy(
                parent[current_name]["children"],
                path[1:],
                resource,
                current_depth + 1,
                full_path
            )
    
    def print_hierarchy_tree(self):
        """Affiche la hiérarchie en arbre texte (tous niveaux)"""
        print("\n" + "="*80)
        print("📊 HIÉRARCHIE DES SPACES DREMIO (TOUS NIVEAUX)")
        print("="*80 + "\n")
        
        for space_name, space_data in self.hierarchy["spaces"].items():
            print(f"📁 {space_name} (Space - Niveau 1)")
            
            # Tables directement sous le space
            direct_tables = space_data.get("tables", [])
            if direct_tables:
                print(f"  └─ 📄 {len(direct_tables)} table(s) directe(s)")
                for table in direct_tables:
                    print(f"     └─ {table['name']} ({table['columns']} col)")
            
            # Afficher l'arborescence récursive
            children = space_data.get("children", {})
            self._print_children(children, indent="  ", is_last=True, depth=2)
            
            print()  # Ligne vide entre spaces
    
    def _print_children(self, children: Dict, indent: str, is_last: bool, depth: int):
        """
        Affiche récursivement les enfants d'un nœud
        
        Args:
            children: Dictionnaire des enfants
            indent: Indentation courante
            is_last: Si c'est le dernier élément du parent
            depth: Profondeur actuelle
        """
        if not children:
            return
        
        items = list(children.items())
        for idx, (name, data) in enumerate(items):
            is_last_item = idx == len(items) - 1
            
            # Symboles d'arbre
            if is_last_item:
                branch = "└── "
                extension = "    "
            else:
                branch = "├── "
                extension = "│   "
            
            is_table = data.get("is_table", False)
            item_type = data.get("type", "folder")
            item_depth = data.get("depth", depth)
            
            if is_table:
                # C'est une table
                columns = data.get("columns", 0)
                print(f"{indent}{branch}📄 {name} ({columns} col) [Niveau {item_depth}]")
            else:
                # C'est un folder
                sub_children = data.get("children", {})
                tables = data.get("tables", [])
                
                # Compter les éléments
                total_items = len(sub_children) + len(tables)
                
                icon = "📂" if item_type == "folder" else "📁"
                print(f"{indent}{branch}{icon} {name} ({total_items} items) [Niveau {item_depth}]")
                
                # Afficher les sous-dossiers récursivement
                if sub_children:
                    self._print_children(
                        sub_children,
                        indent + extension,
                        is_last_item,
                        depth + 1
                    )
                
                # Afficher les tables directes
                if tables:
                    for t_idx, table in enumerate(tables):
                        is_last_table = t_idx == len(tables) - 1 and not sub_children
                        t_branch = "└── " if is_last_table else "├── "
                        cols = table.get("columns", 0)
                        t_name = table.get("name", "unknown")
                        print(f"{indent}{extension}{t_branch}📄 {t_name} ({cols} col) [Niveau {item_depth + 1}]")
    
    def generate_statistics(self) -> Dict:
        """Génère des statistiques sur la hiérarchie"""
        stats = {
            "total_spaces": len(self.hierarchy["spaces"]),
            "total_folders": 0,
            "total_tables": 0,
            "max_depth": 0,
            "by_space": {},
            "by_depth": {}
        }
        
        for space_name, space_data in self.hierarchy["spaces"].items():
            space_stats = {
                "folders": 0,
                "tables": 0,
                "max_depth": 1
            }
            
            # Compter récursivement
            children = space_data.get("children", {})
            direct_tables = space_data.get("tables", [])
            
            space_stats["tables"] += len(direct_tables)
            
            self._count_recursive(children, space_stats, current_depth=2)
            
            stats["total_folders"] += space_stats["folders"]
            stats["total_tables"] += space_stats["tables"]
            stats["by_space"][space_name] = space_stats
            
            if space_stats["max_depth"] > stats["max_depth"]:
                stats["max_depth"] = space_stats["max_depth"]
        
        return stats
    
    def _count_recursive(self, children: Dict, stats: Dict, current_depth: int):
        """Compte récursivement folders et tables"""
        for name, data in children.items():
            is_table = data.get("is_table", False)
            
            if is_table:
                stats["tables"] += 1
            else:
                stats["folders"] += 1
                sub_children = data.get("children", {})
                if sub_children:
                    self._count_recursive(sub_children, stats, current_depth + 1)
                
                # Tables directes dans ce folder
                tables = data.get("tables", [])
                stats["tables"] += len(tables)
            
            if current_depth > stats.get("max_depth", 0):
                stats["max_depth"] = current_depth
    
    def print_statistics(self):
        """Affiche les statistiques"""
        stats = self.generate_statistics()
        
        print("\n" + "="*80)
        print("📊 STATISTIQUES DE LA HIÉRARCHIE")
        print("="*80 + "\n")
        
        print(f"📁 Total Spaces:                   {stats['total_spaces']}")
        print(f"📂 Total Folders:                  {stats['total_folders']}")
        print(f"📄 Total Tables:                   {stats['total_tables']}")
        print(f"📏 Profondeur maximale:            {stats['max_depth']} niveaux")
        print()
        
        print("Détail par Space:")
        print("-" * 80)
        for space_name, space_stats in stats["by_space"].items():
            print(f"\n📁 {space_name}:")
            print(f"   ├─ Folders:       {space_stats['folders']}")
            print(f"   ├─ Tables:        {space_stats['tables']}")
            print(f"   └─ Profondeur:    {space_stats['max_depth']} niveaux")
        
        print("\n" + "="*80 + "\n")
    
    def save_to_files(self):
        """Sauvegarde la hiérarchie dans plusieurs formats"""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # JSON complet
        json_file = f"spaces_hierarchy_{timestamp}.json"
        with open(json_file, 'w', encoding='utf-8') as f:
            json.dump(self.hierarchy, f, indent=2, ensure_ascii=False)
        logger.info(f"💾 Hiérarchie JSON sauvegardée: {json_file}")
        
        # Arbre texte
        tree_file = f"spaces_hierarchy_tree_{timestamp}.txt"
        with open(tree_file, 'w', encoding='utf-8') as f:
            # Rediriger stdout vers fichier
            import sys
            old_stdout = sys.stdout
            sys.stdout = f
            self.print_hierarchy_tree()
            self.print_statistics()
            sys.stdout = old_stdout
        logger.info(f"📄 Arbre texte sauvegardé: {tree_file}")
        
        # Markdown lisible
        md_file = f"spaces_hierarchy_{timestamp}.md"
        self._generate_markdown(md_file)
        logger.info(f"📝 Documentation Markdown sauvegardée: {md_file}")
        
        return {
            "json": json_file,
            "tree": tree_file,
            "markdown": md_file
        }
    
    def _generate_markdown(self, filename: str):
        """Génère un document Markdown avec la hiérarchie"""
        stats = self.generate_statistics()
        
        with open(filename, 'w', encoding='utf-8') as f:
            f.write("# Hiérarchie des Spaces Dremio\n\n")
            f.write(f"📅 **Date de capture**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
            
            f.write("## 📊 Statistiques Globales\n\n")
            f.write(f"- **Total Spaces**: {stats['total_spaces']}\n")
            f.write(f"- **Total Folders**: {stats['total_folders']}\n")
            f.write(f"- **Total Tables**: {stats['total_tables']}\n")
            f.write(f"- **Profondeur maximale**: {stats['max_depth']} niveaux\n\n")
            
            f.write("---\n\n")
            f.write("## 🗂️ Structure Détaillée (Tous Niveaux)\n\n")
            
            for space_name, space_data in self.hierarchy["spaces"].items():
                f.write(f"### 📁 {space_name} (Space - Niveau 1)\n\n")
                
                space_stats = stats["by_space"].get(space_name, {})
                f.write(f"- Folders: {space_stats.get('folders', 0)}\n")
                f.write(f"- Tables: {space_stats.get('tables', 0)}\n")
                f.write(f"- Profondeur: {space_stats.get('max_depth', 1)} niveaux\n\n")
                
                # Tables directes sous space
                direct_tables = space_data.get("tables", [])
                if direct_tables:
                    f.write("**Tables directes:**\n\n")
                    for table in direct_tables:
                        f.write(f"- 📄 `{table['name']}` ({table['columns']} colonnes)\n")
                    f.write("\n")
                
                # Structure récursive
                children = space_data.get("children", {})
                if children:
                    f.write("**Structure:**\n\n")
                    self._write_markdown_recursive(f, children, indent=0, depth=2)
                
                f.write("\n---\n\n")
    
    def _write_markdown_recursive(self, f, children: Dict, indent: int, depth: int):
        """Écrit récursivement la structure en Markdown"""
        for name, data in children.items():
            is_table = data.get("is_table", False)
            prefix = "  " * indent
            
            if is_table:
                columns = data.get("columns", 0)
                f.write(f"{prefix}- 📄 `{name}` ({columns} colonnes) [Niveau {depth}]\n")
            else:
                sub_children = data.get("children", {})
                tables = data.get("tables", [])
                total = len(sub_children) + len(tables)
                
                f.write(f"{prefix}- 📁 `{name}` ({total} items) [Niveau {depth}]\n")
                
                # Tables directes
                if tables:
                    for table in tables:
                        f.write(f"{prefix}  - 📄 `{table['name']}` ({table['columns']} colonnes) [Niveau {depth+1}]\n")
                
                # Sous-dossiers
                if sub_children:
                    self._write_markdown_recursive(f, sub_children, indent + 1, depth + 1)


def main():
    """Point d'entrée principal"""
    print("╔" + "="*78 + "╗")
    print("║" + " "*20 + "CAPTURE HIÉRARCHIE DREMIO" + " "*33 + "║")
    print("╚" + "="*78 + "╝\n")
    
    # Configuration depuis variables d'environnement ou valeurs par défaut
    import os
    DREMIO_URL = os.getenv("DREMIO_URL", "http://localhost:9047")
    DREMIO_USER = os.getenv("DREMIO_USER", "admin")
    DREMIO_PASSWORD = os.getenv("DREMIO_PASSWORD", "admin123")
    
    print("⚙️  Configuration:")
    print(f"   - Dremio URL: {DREMIO_URL}")
    print(f"   - Utilisateur: {DREMIO_USER}\n")
    print("💡 Astuce: Définissez DREMIO_URL, DREMIO_USER, DREMIO_PASSWORD comme variables d'environnement\n")
    
    # Créer le capteur
    capture = SpaceHierarchyCapture(DREMIO_URL, DREMIO_USER, DREMIO_PASSWORD)
    
    # Connexion
    if not capture.connect():
        logger.error("❌ Impossible de se connecter à Dremio")
        return 1
    
    # Capturer la hiérarchie
    try:
        capture.capture_hierarchy()
        
        # Afficher dans la console
        capture.print_hierarchy_tree()
        capture.print_statistics()
        
        # Sauvegarder dans des fichiers
        files = capture.save_to_files()
        
        print("\n✅ Capture terminée avec succès!\n")
        print("📁 Fichiers générés:")
        for file_type, filename in files.items():
            print(f"   - {filename}")
        print()
        
        return 0
        
    except Exception as e:
        logger.error(f"❌ Erreur lors de la capture: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    exit(main())
