"""
Client Dremio standalone pour exploration de la hiérarchie
Sans dépendance à OpenMetadata
"""

import logging
import requests
from typing import List, Dict, Optional, Set

logger = logging.getLogger(__name__)


class DremioClient:
    """Client Dremio pour découverte automatique des ressources"""
    
    def __init__(self, url: str, username: str, password: str):
        self.url = url
        self.username = username
        self.password = password
        self.token = None
        self.headers = {}
        self._visited: Set[str] = set()
    
    def authenticate(self) -> bool:
        """Authentifie auprès de Dremio et récupère le token"""
        try:
            response = requests.post(
                f"{self.url}/apiv2/login",
                json={"userName": self.username, "password": self.password},
                headers={"Content-Type": "application/json"},
                timeout=10
            )
            if response.status_code == 200:
                self.token = response.json()["token"]
                self.headers = {"Authorization": f"_dremio{self.token}"}
                logger.info("✅ Authentification Dremio réussie")
                return True
            else:
                logger.error(f"❌ Échec authentification: {response.status_code}")
                return False
        except Exception as e:
            logger.error(f"❌ Erreur authentification: {e}")
            return False
    
    def get_catalog_item(self, path: str = None) -> Optional[Dict]:
        """Récupère un élément du catalogue par path ou le catalogue racine"""
        try:
            if path:
                url = f"{self.url}/api/v3/catalog/by-path/{path}"
            else:
                url = f"{self.url}/api/v3/catalog"
            
            response = requests.get(url, headers=self.headers, timeout=10)
            if response.status_code == 200:
                return response.json()
            elif response.status_code == 404:
                logger.debug(f"Ressource introuvable: {path}")
                return None
            else:
                logger.warning(f"Erreur {response.status_code} pour {path or 'catalogue racine'}")
                return None
        except requests.Timeout:
            logger.warning(f"Timeout pour {path or 'catalogue racine'}")
            return None
        except Exception as e:
            logger.error(f"Erreur récupération {path}: {e}")
            return None
    
    def get_dataset_schema(self, dataset_id: str) -> Optional[Dict]:
        """Récupère le schéma détaillé d'un dataset (colonnes, types, etc.)"""
        try:
            url = f"{self.url}/api/v3/catalog/{dataset_id}"
            response = requests.get(url, headers=self.headers, timeout=10)
            if response.status_code == 200:
                return response.json()
            return None
        except Exception as e:
            logger.debug(f"Erreur récupération schéma {dataset_id}: {e}")
            return None
    
    def discover_all_resources(self) -> List[Dict]:
        """
        Point d'entrée principal: découvre toutes les ressources Dremio
        """
        logger.info("🔍 Démarrage auto-discovery Dremio...")
        resources = []
        self._visited.clear()
        
        # Récupérer catalogue racine
        catalog = self.get_catalog_item()
        if not catalog:
            logger.error("❌ Impossible de récupérer le catalogue racine")
            return resources
        
        # Explorer récursivement tous les items racine
        items = catalog.get("data", [])
        logger.info(f"📦 {len(items)} items racine trouvés")
        
        for item in items:
            self._explore_item_deep(item, resources)
        
        logger.info(f"✅ Découverte terminée: {len(resources)} ressources")
        
        # Statistiques par type
        type_counts = {}
        for res in resources:
            res_type = res.get("type", "unknown")
            type_counts[res_type] = type_counts.get(res_type, 0) + 1
        
        logger.info(f"📊 Répartition: {dict(type_counts)}")
        return resources
    
    def _explore_item_deep(self, item: Dict, resources: List[Dict]):
        """Explore récursivement un item"""
        path = item.get("path", [])
        path_str = ".".join(path) if path else ""
        
        # Éviter cycles
        if path_str in self._visited:
            return
        self._visited.add(path_str)
        
        # Normaliser le type
        item_type = item.get("type", item.get("entityType", "UNKNOWN"))
        container_type = item.get("containerType", "")
        item_id = item.get("id", "")
        
        if item_type == "CONTAINER":
            if container_type == "SPACE":
                entity_type = "space"
            elif container_type == "HOME":
                entity_type = "home"
            elif container_type == "SOURCE":
                entity_type = "source"
            elif container_type == "FOLDER":
                entity_type = "folder"
            else:
                entity_type = "folder"
        elif item_type == "DATASET":
            entity_type = "dataset"
        else:
            entity_type = item_type.lower() if item_type else "unknown"
        
        resource = {
            "id": item_id,
            "path": path,
            "full_path": path_str,
            "type": entity_type
        }
        
        # Pour datasets: récupérer schéma et colonnes
        if entity_type == "dataset" and item_id:
            logger.debug(f"  📄 Schéma pour: {path_str}")
            schema = self.get_dataset_schema(item_id)
            if schema:
                resource["schema"] = schema
                resource["columns"] = self._extract_columns(schema)
        
        resources.append(resource)
        logger.info(f"✓ [{entity_type.upper():7}] {path_str}")
        
        # Explorer conteneurs
        if entity_type in ["space", "source", "folder", "home"] and path:
            container_path = "/".join(path)
            container_data = self.get_catalog_item(container_path)
            if container_data:
                children = container_data.get("children", [])
                if children:
                    logger.debug(f"    → {len(children)} enfants")
                    for child in children:
                        self._explore_item_deep(child, resources)
    
    def _extract_columns(self, schema: Dict) -> List[Dict]:
        """Extrait colonnes avec types"""
        columns = []
        fields = schema.get("fields", [])
        
        for idx, field in enumerate(fields, start=1):
            column = {
                "name": field.get("name", f"column_{idx}"),
                "dataType": field.get("type", {}).get("name", "VARCHAR"),
                "ordinalPosition": idx,
                "description": field.get("description", "")
            }
            columns.append(column)
        
        return columns
