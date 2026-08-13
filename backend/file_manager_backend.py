"""
Hermes File Manager Plugin Backend

This module provides file management capabilities for the Hermes desktop app.
It allows browsing files on the server, uploading/downloading files,
deleting files, and viewing/editing text documents.

Usage:
    The plugin exposes these endpoints via ctx.rest or /api/plugins/file-manager:
    
    - GET  /list?path=<path>          - List files in a directory
    - POST /read                        - Read a file's content
    - POST /write                       - Write content to a file
    - DELETE /delete                    - Delete a file or directory
    - POST /upload                      - Upload a file (multipart/form-data)
"""

import os
from pathlib import Path
from typing import Dict, Any


class FileManagerPlugin:
    """Backend for file manager functionality"""
    
    def __init__(self):
        self.base_path = Path("/home/life/workspace").resolve()
    
    def list_files(self, path="."):
        """List files and directories in a given path"""
        try:
            full_path = (self.base_path / path).resolve()
            
            # Security check - ensure we stay within base_path
            if not str(full_path).startswith(str(self.base_path)):
                return {"error": "Access denied", "files": [], "current_path": str(path)}
            
            if not full_path.exists():
                return {"error": f"Path does not exist: {path}", "files": [], "current_path": str(path)}
            
            if not full_path.is_dir():
                return {"error": f"Not a directory: {path}", "files": [], "current_path": str(path)}
            
            items = []
            for item in sorted(full_path.iterdir()):
                try:
                    stat = item.stat()
                    items.append({
                        "name": item.name,
                        "path": str(item.relative_to(self.base_path)),
                        "type": "directory" if item.is_dir() else "file",
                        "size": stat.st_size,
                        "modified": stat.st_mtime,
                        "readable": os.access(item, os.R_OK),
                        "writable": os.access(item, os.W_OK)
                    })
                except (OSError, PermissionError):
                    continue
            
            return {
                "success": True,
                "files": items,
                "current_path": str(path) if path != "." else "",
                "parent_path": str(Path(path).parent) if path and path != "." else None
            }
        except Exception as e:
            return {"error": str(e), "files": [], "current_path": str(path)}
    
    def read_file(self, path):
        """Read a text file's content"""
        try:
            full_path = (self.base_path / path).resolve()
            
            # Security check
            if not str(full_path).startswith(str(self.base_path)):
                return {"error": "Access denied"}
            
            if not full_path.exists():
                return {"error": f"File does not exist: {path}"}
            
            if full_path.is_dir():
                return {"error": f"Is a directory: {path}"}
            
            try:
                with open(full_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                
                # Check for binary content
                if '\x00' in content[:1024]:
                    return {
                        "error": "Binary file detected - cannot display",
                        "is_binary": True,
                        "size": full_path.stat().st_size
                    }
                
                return {
                    "success": True,
                    "content": content,
                    "filename": full_path.name,
                    "path": str(Path(path)),
                    "size": len(content),
                    "readable": True,
                    "writable": os.access(full_path, os.W_OK)
                }
            except UnicodeDecodeError:
                return {
                    "error": "File appears to be binary or uses non-UTF-8 encoding",
                    "is_binary": True,
                    "size": full_path.stat().st_size
                }
        except PermissionError:
            return {"error": "Permission denied"}
        except Exception as e:
            return {"error": str(e)}
    
    def write_file(self, path, content):
        """Write content to a text file"""
        try:
            full_path = (self.base_path / path).resolve()
            
            # Security check
            if not str(full_path).startswith(str(self.base_path)):
                return {"error": "Access denied"}
            
            with open(full_path, 'w', encoding='utf-8') as f:
                f.write(content)
            
            return {
                "success": True,
                "message": "File saved successfully: " + path,
                "size": len(content)
            }
        except PermissionError:
            return {"error": "Permission denied - file may be read-only"}
        except Exception as e:
            return {"error": str(e)}
    
    def delete_file(self, path):
        """Delete a file or directory"""
        try:
            full_path = self.base_path / path
            
            # Security check
            resolved_full_path = full_path.resolve()
            if not str(resolved_full_path).startswith(str(self.base_path)):
                return {"error": "Access denied"}
            
            if resolved_full_path.is_dir():
                # Only allow deleting empty directories for safety
                if any(resolved_full_path.iterdir()):
                    return {"error": "Cannot delete non-empty directory"}
                resolved_full_path.rmdir()
            else:
                resolved_full_path.unlink()
            
            return {"success": True, "message": f"Deleted: {path}"}
        except PermissionError:
            return {"error": "Permission denied"}
        except FileNotFoundError:
            return {"error": "File or directory not found"}
        except Exception as e:
            return {"error": str(e)}
    
    def upload_file(self, filename, content, path="."):
        """Upload a file (content is provided as string/base64)"""
        try:
            target_path = (self.base_path / path / filename).resolve()
            
            # Security check - ensure we stay within base_path
            if not str(target_path).startswith(str(self.base_path)):
                return {"error": "Access denied"}
            
            # Create parent directories if needed
            target_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Write the file
            with open(target_path, 'wb') as f:
                import base64
                # Try to decode base64 first, otherwise write as text
                try:
                    decoded_content = base64.b64decode(content)
                    f.write(decoded_content)
                except Exception:
                    f.write(content.encode('utf-8'))
            
            return {
                "success": True,
                "message": f"File uploaded successfully: {filename}",
                "path": str(Path(path) / filename),
                "size": target_path.stat().st_size
            }
        except Exception as e:
            return {"error": str(e)}
