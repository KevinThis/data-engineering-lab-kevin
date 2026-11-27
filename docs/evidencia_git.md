# Evidencia de Git

> Pendiente: completar con la salida real de los comandos después de crear la rama y el commit.

## Flujo

Repositorio: https://github.com/KevinThis/data-engineering-lab-kevin

1. `main`: commit inicial con `.gitignore`.
2. `release`: se crea desde `main`.
3. `feature/preparacion-csv`: se crea desde `release` con el trabajo de la actividad.
   `logs/`, `data/processed/`, `data/rejected/` y `data/temp/` quedan excluidos por `.gitignore`.
4. Pull request `feature/preparacion-csv` → `release`; después `release` → `main`.

## Comandos

```powershell
git init
git branch -M main
git add .gitignore
git commit -m "chore: configurar gitignore del proyecto"
git remote add origin https://github.com/KevinThis/data-engineering-lab-kevin.git
git push -u origin main

git switch -c release
git push -u origin release

git switch -c feature/preparacion-csv
git add README.md requirements.txt src tests data/incoming docs
git commit -m "feat: preparación y validación de los cinco CSV del caso 14"
git push -u origin feature/preparacion-csv
```

## Salida

Rama:

```
(pegar aquí la salida de: git branch -a)
```

Commit:

```
(pegar aquí la salida de: git log --oneline -3)
```

Estado:

```
(pegar aquí la salida de: git status)
```
