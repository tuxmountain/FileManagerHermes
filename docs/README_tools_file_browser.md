# tools_file_browser

Petit module Python pour naviguer dans les fichiers sans interface graphique.

## Fonctions

- `list_dir(path=".", pattern=None)` - Liste le contenu d'un répertoire
- `read_text(filepath)` - Lit un fichier texte
- `write_text(filepath, content, overwrite=True)` - Écrit dans un fichier

## Exemples

```python
from tools_file_browser import list_dir, read_text, write_text

# Lister les fichiers
files = list_dir(".", "*.py")

# Lire un fichier
content = read_text("tools_file_browser.py")

# Écrire dans un fichier
write_text("output.txt", "Bonjour le monde!")
```
