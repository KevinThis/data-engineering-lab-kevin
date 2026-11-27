# Evidencia de Git

> Salida real de los comandos en el equipo del alumno, 27 de noviembre de 2026.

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

Rama (`git branch -a`):

```
* feature/preparacion-csv
  main
  release
  remotes/origin/feature/preparacion-csv
  remotes/origin/main
  remotes/origin/release
```

Commits (`git log --oneline -3`):

```
3088988 (HEAD -> feature/preparacion-csv, origin/feature/preparacion-csv) feat: preparación y validación de los cinco CSV del caso 14
f8abb18 (origin/release, origin/main, release, main) chore: configurar gitignore del proyecto
```

Autor y fecha (`git log -2 --format="%h | %an | %ad | %s" --date=iso`):

```
3088988 | Kevin Avendaño Ramirez | 2026-11-27 14:11:37 -0600 | feat: preparación y validación de los cinco CSV del caso 14
f8abb18 | Kevin Avendaño Ramirez | 2026-11-27 14:11:33 -0600 | chore: configurar gitignore del proyecto
```

Estado (`git status`):

```
On branch feature/preparacion-csv
Your branch is up to date with 'origin/feature/preparacion-csv'.

nothing to commit, working tree clean
```

Archivos versionados: 70. Ninguno pertenece a `logs/`, `data/processed/`, `data/rejected/`, `data/temp/` ni `.venv/`
(excluidos por `.gitignore`); esas salidas y `logs/pipeline.log` se entregan en el ZIP.

Pull request pendiente: `feature/preparacion-csv` → `release`
(https://github.com/KevinThis/data-engineering-lab-kevin/pull/new/feature/preparacion-csv).
