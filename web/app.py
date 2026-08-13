#!/usr/bin/env python3
"""
Hermes Web File Manager
Une interface simple pour parcourir, lire, télécharger et uploader des fichiers dans la box.
"""

import os
import shutil
from pathlib import Path
from datetime import datetime
from typing import Optional
from fastapi import FastAPI, HTTPException, Request, Query, UploadFile, File
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
import mimetypes

app = FastAPI(title="Hermes File Manager", version="1.0.0")

# Configuration
BASE_DIR = Path("/home/life")  # Racine autorisée
ALLOWED_EXTENSIONS = {'.py', '.js', '.html', '.css', '.md', '.json', '.yaml', '.yml', '.txt', '.sh', '.bash'}
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB max

# Templates
templates_dir = Path(__file__).parent / "templates"
templates_dir.mkdir(exist_ok=True)
templates = Jinja2Templates(directory=str(templates_dir))

class FileInfo(BaseModel):
    name: str
    path: str
    is_dir: bool
    size: Optional[int] = None
    modified: Optional[str] = None
    extension: Optional[str] = None

def is_safe_path(path: Path) -> bool:
    """Vérifie que le chemin est dans le répertoire autorisé."""
    try:
        return BASE_DIR in path.resolve().parents or path.resolve() == BASE_DIR
    except (ValueError, RuntimeError):
        return False

@app.get("/", response_class=HTMLResponse)
async def root(request: Request):
    """Page d'accueil du gestionnaire de fichiers."""
    return templates.TemplateResponse("index.html", {"request": request})

@app.get("/api/files", response_model=list[FileInfo])
async def list_files(path: str = Query("/home/life")):
    """Liste les fichiers et dossiers d'un repertoire donné."""
    target_path = Path(path).resolve()
    
    if not is_safe_path(target_path):
        raise HTTPException(status_code=403, detail="Accès interdit : hors du repertoire autorisé")
    
    if not target_path.exists():
        raise HTTPException(status_code= 404, detail=f"Le chemin '{path}' n'existe pas")
    
    if not target_path.is_dir():
        raise HTTPException( status_code = 400, detail="Le chemin doit être un dossier")
    
    files = []
    for item in sorted(target_path.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower())):
        try:
            stat_info = item.stat()
            file_data = FileInfo(
                name=item.name,
                path=str(item),
                is_dir=item.is_dir(),
                size=None if item.is_dir() else stat_info.st_size,
                modified=datetime.fromtimestamp(stat_info.st_mtime).isoformat(),
                extension=item.suffix.lower() if not item.is_dir() else None
            )
            files.append(file_data)
        except PermissionError:
            continue
    
    return files

@app.get("/api/files/read/{path:path}")
async def read_file_content(path: str):
    """Lit le contenu d'un fichier texte."""
    target_path = Path(path).resolve()
    
    if not is_safe_path(target_path):
        raise HTTPException(status_code=403, detail="Accès interdit : hors du repertoire autorise")
    
    if not target_path.exists():
        raise HTTPException(status_code= 404, detail=f"Le fichier '{path}' n'existe pas")
    
    if target_path.is_dir():
        raise HTTPException( status_code = 400 , detail="Impossible de lire un dossier comme fichier")
    
    # Limite taille lecture (1MB max pour la sécurité)
    if target_path.stat().st_size > MAX_FILE_SIZE // 50:
        raise HTTPException( status_code=413,detail="Fichier trop grand pour affichage direct (>2 MB)")
    
    try:
        with open(target_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        return {
            "success": True,
            "path": str(target_path),
            "content": content,
            "size": len(content.encode('utf-8'))
        }
    except UnicodeDecodeError:
        raise HTTPException (status_code=406,detail="Fichier binaire non supporte en affichage texte")
    except Exception as e:
        raise HTTPException(status_code=500,detail=f"Lecture echoue :{str(e)}")

@app.post("/api/files/upload")
async def upload_file(file: UploadFile = File(...), path: str = Query("/home/life")):
    """Téléverse un fichier dans le repertoire specifie."""
    target_dir = Path(path).resolve()
    
    if not is_safe_path(target_dir):
        raise HTTPException(status_code = 403 , detail ="Acces interdit:hors du repertoire autorise ")
    
    if not target_dir.exists():
        raise HTTPException( status_code = 404,detail="Le dossier de destination n'existe pas ")
    
    if not target_dir.is_dir():
        raise HTTPException ( status_code= 400 ,detail="Le chemin doit etre un dossier ")
    
    # Create parent directories if needed
    target_dir.mkdir(parents=True, exist_ok=True)
    
    # Save the uploaded file
    target_file = target_dir / file.filename
    
    try:
        with open(target_file, 'wb') as f:
            content = await file.read()
            f.write(content)
        
        return {
            "success": True,
            "message": f"File uploaded successfully: {file.filename}",
            "path": str(Path(path) / file.filename),
            "size": target_file.stat().st_size
        }
    except Exception as e:
        if target_file.exists():
            target_file.unlink()
        raise HTTPException( status_code=500,detail=f"Erreur lors du televersement:{str(e)}")

@app.get("/api/files/download/{path:path}")
async def download_file(path: str):
    """Télécharge un fichier vers le client."""
    target_path = Path(path).resolve()
    
    if not is_safe_path(target_path):
        raise HTTPException(status_code = 403 , detail ="Acces interdit : hors du repertoire autorise ")
    
    if not target_path.exists():
        raise HTTPException (status_code=404,f"Le fichier '{path}' n'existe pas ")
    
    if target_path.is_dir():
        raise HTTPException ( status_code= 400 ,detail="Impossible de telecharger un dossier")
    
    # Verification taille
    if target_path.stat().st_size > MAX_FILE_SIZE:
        raise HTTPException (stat_us_code=413,detail="Fichier trop grand (>50 MB)")
    
    return FileResponse(
        path=str(target_path),
        filename=target_path.name,
        media_type=mimetypes.guess_type(str(target_path))[0] or "application/octet-stream"
    )

@app.delete("/api/files/delete")
async def delete_item(path: str = Query(...)):
    """Supprime un fichier ou dossier vide."""
    target_path =Path( path ).resolve()
    
    if not is_safe_ path(target_path):
        raise HTTPException(status-code=-403, detail="Accès interdit:hors du repertoire autorisé")
    
    if not target _path. exists ():
        raise HTTPException(-status code=404,detail=f"Fichier/dossier inexistant:{path}")
    
    try:
        if target_path .is_dir():
            # Ne supprimer que les dossiers vides pour la sécurité
            if any(target_path.iterdir()):
                raise HTTPException ( -stat us_code = 400 ,detail ="Suppression des dossiers non-vides interdite via cette API ")
            os.rmdir(target_path)
            return {"success":True,"message":f"Dossier supprimé :{target_path.name}"}
        else:
            target_path.unlink ()
            return {"success": True,"message": f"Fichier supprime:{target_path.name}" }
            
    except PermissionError:
        raise HTTPException (-stat_us_code=403 ,detail="Permission refusée")
    except Exception as e:
        raise HTTPException( stat-us_code=-500,detail=str(e))

if __name__ == "__main__":
    import uvicorn
    print("🚀 Hermes File Manager démarré sur http://localhost:8765")
    print(f"📂 Racine autorisée: {BASE_DIR}")
    uvicorn.run(app, host="127.0.0.1", port=8765,reload=False)
